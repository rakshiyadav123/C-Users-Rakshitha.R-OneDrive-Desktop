"""Zero-dependency HTTP + WebSocket multiplayer game server for Neon Arena.

Uses only Python 3.13 standard library modules (`asyncio`, `hashlib`, `base64`,
`json`, `math`, `mimetypes`, `os`, `random`, `struct`, `time`, `urllib.parse`).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import math
import mimetypes
import os
import random
import string
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

WEBSOCKET_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

ARENA_WIDTH = 1600
ARENA_HEIGHT = 1000
PLAYER_RADIUS = 20
BULLET_RADIUS = 6
POWERUP_RADIUS = 16

PLAYER_SPEED = 290.0
DASH_SPEED = 760.0
DASH_DURATION = 0.16
DASH_COOLDOWN = 2.0
FIRE_COOLDOWN = 0.22
RAPID_FIRE_COOLDOWN = 0.11
BULLET_SPEED = 740.0
BULLET_DAMAGE = 25
BULLET_TTL = 1.6
MAX_HP = 100
RESPAWN_TIME = 2.5
ROUND_DURATION = 150.0
SCORE_LIMIT = 15
TICK_RATE = 30
MAX_PLAYERS_PER_ROOM = 8

PALETTE = [
    "#00f5d4",  # neon cyan
    "#ff4d8d",  # neon pink
    "#fee440",  # electric yellow
    "#9b5de5",  # ultraviolet
    "#ff9f1c",  # solar orange
    "#38b6ff",  # sky laser
    "#7ae582",  # toxic mint
    "#ff595e",  # crimson
]

BOT_NAMES = [
    "VortexBot",
    "NovaAI",
    "PulseUnit",
    "Cipher9",
    "ZephyrBot",
    "FluxCore",
    "EchoBot",
    "ApexNode",
]

# Symmetrical cover obstacles for tactical arena movement
OBSTACLES = [
    {"x": 300, "y": 220, "w": 140, "h": 44},
    {"x": 1160, "y": 220, "w": 140, "h": 44},
    {"x": 300, "y": 736, "w": 140, "h": 44},
    {"x": 1160, "y": 736, "w": 140, "h": 44},
    {"x": 740, "y": 440, "w": 120, "h": 120},
    {"x": 490, "y": 440, "w": 44, "h": 120},
    {"x": 1066, "y": 440, "w": 44, "h": 120},
    {"x": 730, "y": 150, "w": 140, "h": 38},
    {"x": 730, "y": 812, "w": 140, "h": 38},
]

PUBLIC_DIR = Path(__file__).resolve().parent / "public"


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def circle_rect_push(cx: float, cy: float, radius: float, rect: dict[str, int]) -> tuple[float, float, bool]:
    """Resolve circle vs axis-aligned rectangle collision, returning adjusted (cx, cy, hit)."""
    rx, ry, rw, rh = rect["x"], rect["y"], rect["w"], rect["h"]
    closest_x = clamp(cx, rx, rx + rw)
    closest_y = clamp(cy, ry, ry + rh)
    dx = cx - closest_x
    dy = cy - closest_y
    dist_sq = dx * dx + dy * dy
    if dist_sq >= radius * radius:
        return cx, cy, False

    if dist_sq > 1e-6:
        dist = math.sqrt(dist_sq)
        overlap = radius - dist
        return cx + (dx / dist) * overlap, cy + (dy / dist) * overlap, True

    # Center is inside rectangle: push out along nearest edge
    left_pen = cx - rx
    right_pen = (rx + rw) - cx
    top_pen = cy - ry
    bottom_pen = (ry + rh) - cy
    min_pen = min(left_pen, right_pen, top_pen, bottom_pen)
    if min_pen == left_pen:
        return rx - radius, cy, True
    if min_pen == right_pen:
        return rx + rw + radius, cy, True
    if min_pen == top_pen:
        return cx, ry - radius, True
    return cx, ry + rh + radius, True


def circle_hits_rect(cx: float, cy: float, radius: float, rect: dict[str, int]) -> bool:
    closest_x = clamp(cx, rect["x"], rect["x"] + rect["w"])
    closest_y = clamp(cy, rect["y"], rect["y"] + rect["h"])
    dx = cx - closest_x
    dy = cy - closest_y
    return dx * dx + dy * dy <= radius * radius


def is_position_clear(x: float, y: float, radius: float) -> bool:
    if x < radius + 12 or x > ARENA_WIDTH - radius - 12:
        return False
    if y < radius + 12 or y > ARENA_HEIGHT - radius - 12:
        return False
    return not any(circle_hits_rect(x, y, radius + 8, obs) for obs in OBSTACLES)


def find_spawn_point(existing_players: list[PlayerState]) -> tuple[float, float]:
    best_pt = (140.0, 140.0)
    best_min_dist = -1.0
    for _ in range(30):
        x = random.uniform(70, ARENA_WIDTH - 70)
        y = random.uniform(70, ARENA_HEIGHT - 70)
        if not is_position_clear(x, y, PLAYER_RADIUS):
            continue
        if not existing_players:
            return x, y
        min_dist = min(
            math.hypot(x - p.x, y - p.y)
            for p in existing_players
            if p.alive
        ) if any(p.alive for p in existing_players) else 9999.0
        if min_dist > best_min_dist:
            best_min_dist = min_dist
            best_pt = (x, y)
    return best_pt


def encode_ws_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    """Encode an unmasked server-to-client WebSocket frame."""
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(127)
        header.extend(struct.pack("!Q", length))
    return bytes(header) + payload


async def read_ws_frame(reader: asyncio.StreamReader) -> tuple[int, bytes] | None:
    """Read a single WebSocket frame from a client stream. Returns None on EOF."""
    try:
        first_two = await reader.readexactly(2)
    except (asyncio.IncompleteReadError, ConnectionError):
        return None

    b1, b2 = first_two[0], first_two[1]
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F

    if length == 126:
        ext = await reader.readexactly(2)
        length = struct.unpack("!H", ext)[0]
    elif length == 127:
        ext = await reader.readexactly(8)
        length = struct.unpack("!Q", ext)[0]

    if length > 1_048_576:
        raise ValueError("WebSocket frame too large")

    mask_key = await reader.readexactly(4) if masked else b""
    payload = await reader.readexactly(length) if length > 0 else b""
    if masked and payload:
        payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))

    return opcode, payload


@dataclass
class PlayerState:
    player_id: str
    name: str
    color: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    hp: int = MAX_HP
    shield: int = 0
    kills: int = 0
    deaths: int = 0
    score: int = 0
    streak: int = 0
    alive: bool = True
    respawn_timer: float = 0.0
    fire_cooldown: float = 0.0
    dash_timer: float = 0.0
    dash_cooldown: float = 0.0
    dash_dx: float = 0.0
    dash_dy: float = 0.0
    speed_boost_timer: float = 0.0
    triple_shot_timer: float = 0.0
    rapid_fire_timer: float = 0.0
    is_bot: bool = False
    # Input state
    input_up: bool = False
    input_down: bool = False
    input_left: bool = False
    input_right: bool = False
    input_shoot: bool = False
    input_dash: bool = False
    bot_strafe_dir: float = 1.0
    bot_decision_timer: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.player_id,
            "name": self.name,
            "color": self.color,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "angle": round(self.angle, 3),
            "hp": self.hp,
            "maxHp": MAX_HP,
            "shield": self.shield,
            "kills": self.kills,
            "deaths": self.deaths,
            "score": self.score,
            "streak": self.streak,
            "alive": self.alive,
            "respawn": round(max(0.0, self.respawn_timer), 1),
            "dashCd": round(max(0.0, self.dash_cooldown), 2),
            "dashing": self.dash_timer > 0,
            "isBot": self.is_bot,
            "buffs": {
                "speed": round(max(0.0, self.speed_boost_timer), 1),
                "triple": round(max(0.0, self.triple_shot_timer), 1),
                "rapid": round(max(0.0, self.rapid_fire_timer), 1),
            },
        }


@dataclass
class BulletState:
    bullet_id: str
    owner_id: str
    color: str
    x: float
    y: float
    vx: float
    vy: float
    ttl: float = BULLET_TTL

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.bullet_id,
            "ownerId": self.owner_id,
            "color": self.color,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "vx": round(self.vx, 1),
            "vy": round(self.vy, 1),
        }


@dataclass
class PowerUpState:
    powerup_id: str
    kind: str  # "heal" | "shield" | "speed" | "triple" | "rapid"
    x: float
    y: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.powerup_id,
            "kind": self.kind,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
        }


class ClientConnection:
    """Represents a connected WebSocket client."""

    def __init__(self, client_id: str, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.client_id = client_id
        self.reader = reader
        self.writer = writer
        self.room_code: str | None = None
        self.player_id: str | None = None
        self.closed = False
        self._send_lock = asyncio.Lock()

    async def send_json(self, payload: dict[str, Any]) -> None:
        if self.closed:
            return
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        frame = encode_ws_frame(data, opcode=0x1)
        async with self._send_lock:
            if self.closed:
                return
            try:
                self.writer.write(frame)
                await self.writer.drain()
            except (ConnectionError, OSError):
                self.closed = True

    async def send_pong(self, payload: bytes) -> None:
        if self.closed:
            return
        frame = encode_ws_frame(payload, opcode=0xA)
        async with self._send_lock:
            if self.closed:
                return
            try:
                self.writer.write(frame)
                await self.writer.drain()
            except (ConnectionError, OSError):
                self.closed = True

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                self.writer.close()
            except OSError:
                pass


class GameRoom:
    """Authoritative simulation and broadcast loop for a multiplayer match room."""

    def __init__(self, code: str, is_public: bool = False) -> None:
        self.code = code
        self.is_public = is_public
        self.clients: dict[str, ClientConnection] = {}
        self.players: dict[str, PlayerState] = {}
        self.bullets: list[BulletState] = []
        self.powerups: list[PowerUpState] = []
        self.events: list[dict[str, Any]] = []
        self.phase: str = "playing"  # "playing" | "gameover"
        self.time_left: float = ROUND_DURATION
        self.gameover_timer: float = 0.0
        self.powerup_spawn_timer: float = 3.0
        self.next_seq = 1
        self.host_id: str | None = None
        self.winner_name: str | None = None
        self._task: asyncio.Task[None] | None = None
        self._last_empty_at = time.monotonic()

    def _gen_id(self, prefix: str) -> str:
        val = f"{prefix}{self.next_seq}"
        self.next_seq += 1
        return val

    def _pick_color(self) -> str:
        used = {p.color for p in self.players.values()}
        for color in PALETTE:
            if color not in used:
                return color
        return random.choice(PALETTE)

    def ensure_running(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    def human_count(self) -> int:
        return len(self.clients)

    def add_human(self, client: ClientConnection, raw_name: str) -> PlayerState:
        clean_name = "".join(ch for ch in raw_name.strip() if ch.isprintable())[:16] or f"Pilot-{client.client_id[-3:]}"
        x, y = find_spawn_point(list(self.players.values()))
        player = PlayerState(
            player_id=client.client_id,
            name=clean_name,
            color=self._pick_color(),
            x=x,
            y=y,
            is_bot=False,
        )
        self.clients[client.client_id] = client
        self.players[player.player_id] = player
        client.room_code = self.code
        client.player_id = player.player_id
        if self.host_id is None or self.host_id not in self.clients:
            self.host_id = client.client_id
        self.events.append({"type": "join", "text": f"{player.name} joined the arena", "color": player.color})
        self.ensure_running()
        return player

    def remove_human(self, client_id: str) -> None:
        client = self.clients.pop(client_id, None)
        player = self.players.pop(client_id, None)
        if client:
            client.room_code = None
            client.player_id = None
        if player:
            self.events.append({"type": "leave", "text": f"{player.name} left the arena", "color": player.color})
        if self.host_id == client_id:
            self.host_id = next(iter(self.clients), None)
        if not self.clients:
            self._last_empty_at = time.monotonic()

    def add_bot(self) -> PlayerState | None:
        if len(self.players) >= MAX_PLAYERS_PER_ROOM:
            return None
        used_names = {p.name for p in self.players.values()}
        available = [n for n in BOT_NAMES if n not in used_names]
        bot_name = random.choice(available) if available else f"Bot-{self.next_seq}"
        bot_id = self._gen_id("bot_")
        x, y = find_spawn_point(list(self.players.values()))
        bot = PlayerState(
            player_id=bot_id,
            name=bot_name,
            color=self._pick_color(),
            x=x,
            y=y,
            is_bot=True,
            bot_strafe_dir=random.choice([-1.0, 1.0]),
        )
        self.players[bot_id] = bot
        self.events.append({"type": "join", "text": f"{bot.name} (AI) deployed", "color": bot.color})
        return bot

    def remove_bot(self) -> bool:
        bot_ids = [pid for pid, p in self.players.items() if p.is_bot]
        if not bot_ids:
            return False
        bot = self.players.pop(bot_ids[-1])
        self.events.append({"type": "leave", "text": f"{bot.name} (AI) recalled", "color": bot.color})
        return True

    def reset_match(self) -> None:
        self.phase = "playing"
        self.time_left = ROUND_DURATION
        self.gameover_timer = 0.0
        self.winner_name = None
        self.bullets.clear()
        self.powerups.clear()
        self.powerup_spawn_timer = 2.0
        for p in self.players.values():
            p.kills = 0
            p.deaths = 0
            p.score = 0
            p.streak = 0
            self._respawn_player(p)
        self.events.append({"type": "system", "text": "New match started! First to 15 kills wins.", "color": "#00f5d4"})

    def _respawn_player(self, p: PlayerState) -> None:
        others = [other for other in self.players.values() if other.player_id != p.player_id]
        p.x, p.y = find_spawn_point(others)
        p.vx = 0.0
        p.vy = 0.0
        p.hp = MAX_HP
        p.shield = 0
        p.alive = True
        p.respawn_timer = 0.0
        p.dash_timer = 0.0
        p.speed_boost_timer = 0.0
        p.triple_shot_timer = 0.0
        p.rapid_fire_timer = 0.0

    def _spawn_powerup(self) -> None:
        if len(self.powerups) >= 5:
            return
        for _ in range(25):
            x = random.uniform(90, ARENA_WIDTH - 90)
            y = random.uniform(90, ARENA_HEIGHT - 90)
            if is_position_clear(x, y, POWERUP_RADIUS + 8):
                kind = random.choice(["heal", "shield", "speed", "triple", "rapid"])
                self.powerups.append(PowerUpState(self._gen_id("pu_"), kind, x, y))
                return

    def _fire_weapon(self, p: PlayerState) -> None:
        cooldown = RAPID_FIRE_COOLDOWN if p.rapid_fire_timer > 0 else FIRE_COOLDOWN
        p.fire_cooldown = cooldown
        angles = [p.angle]
        if p.triple_shot_timer > 0:
            angles = [p.angle - 0.17, p.angle, p.angle + 0.17]

        for ang in angles:
            bx = p.x + math.cos(ang) * (PLAYER_RADIUS + 8)
            by = p.y + math.sin(ang) * (PLAYER_RADIUS + 8)
            self.bullets.append(
                BulletState(
                    bullet_id=self._gen_id("b_"),
                    owner_id=p.player_id,
                    color=p.color,
                    x=bx,
                    y=by,
                    vx=math.cos(ang) * BULLET_SPEED,
                    vy=math.sin(ang) * BULLET_SPEED,
                )
            )
        self.events.append({"type": "shoot", "playerId": p.player_id, "x": round(p.x, 1), "y": round(p.y, 1)})

    def _update_bot_ai(self, bot: PlayerState, dt: float) -> None:
        if not bot.alive:
            return
        bot.bot_decision_timer -= dt
        if bot.bot_decision_timer <= 0:
            bot.bot_decision_timer = random.uniform(0.6, 1.4)
            bot.bot_strafe_dir = random.choice([-1.0, 1.0])

        # Find nearest living opponent
        targets = [p for p in self.players.values() if p.player_id != bot.player_id and p.alive]
        bot.input_up = bot.input_down = bot.input_left = bot.input_right = False
        bot.input_shoot = False
        bot.input_dash = False

        if not targets:
            return

        nearest = min(targets, key=lambda t: math.hypot(t.x - bot.x, t.y - bot.y))
        dx = nearest.x - bot.x
        dy = nearest.y - bot.y
        dist = math.hypot(dx, dy)
        target_angle = math.atan2(dy, dx)

        # Slight aim jitter so bots are fun and fair
        bot.angle = target_angle + math.sin(time.monotonic() * 2.5 + hash(bot.player_id) % 10) * 0.08

        # Seek power-up if low HP
        move_dx = 0.0
        move_dy = 0.0
        if bot.hp < 55 and self.powerups:
            nearest_pu = min(self.powerups, key=lambda pu: math.hypot(pu.x - bot.x, pu.y - bot.y))
            pu_ang = math.atan2(nearest_pu.y - bot.y, nearest_pu.x - bot.x)
            move_dx = math.cos(pu_ang)
            move_dy = math.sin(pu_ang)
        else:
            if dist > 320:
                move_dx += math.cos(target_angle)
                move_dy += math.sin(target_angle)
            elif dist < 170:
                move_dx -= math.cos(target_angle)
                move_dy -= math.sin(target_angle)
            # Strafe perpendicular
            perp = target_angle + (math.pi / 2) * bot.bot_strafe_dir
            move_dx += math.cos(perp) * 0.85
            move_dy += math.sin(perp) * 0.85

        # Avoid arena edges
        if bot.x < 120:
            move_dx += 1.2
        elif bot.x > ARENA_WIDTH - 120:
            move_dx -= 1.2
        if bot.y < 120:
            move_dy += 1.2
        elif bot.y > ARENA_HEIGHT - 120:
            move_dy -= 1.2

        bot.input_left = move_dx < -0.25
        bot.input_right = move_dx > 0.25
        bot.input_up = move_dy < -0.25
        bot.input_down = move_dy > 0.25
        bot.input_shoot = dist < 680
        if bot.dash_cooldown <= 0 and dist < 140:
            bot.input_dash = True

    def step(self, dt: float) -> None:
        if self.phase == "gameover":
            self.gameover_timer -= dt
            if self.gameover_timer <= 0:
                self.reset_match()
            return

        self.time_left = max(0.0, self.time_left - dt)
        self.powerup_spawn_timer -= dt
        if self.powerup_spawn_timer <= 0:
            self.powerup_spawn_timer = 5.5
            self._spawn_powerup()

        # Update players
        for p in list(self.players.values()):
            if p.is_bot:
                self._update_bot_ai(p, dt)

            if not p.alive:
                p.respawn_timer -= dt
                if p.respawn_timer <= 0:
                    self._respawn_player(p)
                continue

            p.fire_cooldown = max(0.0, p.fire_cooldown - dt)
            p.dash_cooldown = max(0.0, p.dash_cooldown - dt)
            p.speed_boost_timer = max(0.0, p.speed_boost_timer - dt)
            p.triple_shot_timer = max(0.0, p.triple_shot_timer - dt)
            p.rapid_fire_timer = max(0.0, p.rapid_fire_timer - dt)

            ix = (1.0 if p.input_right else 0.0) - (1.0 if p.input_left else 0.0)
            iy = (1.0 if p.input_down else 0.0) - (1.0 if p.input_up else 0.0)
            mag = math.hypot(ix, iy)
            if mag > 0:
                ix /= mag
                iy /= mag

            if p.input_dash and p.dash_cooldown <= 0 and p.dash_timer <= 0:
                p.input_dash = False
                p.dash_timer = DASH_DURATION
                p.dash_cooldown = DASH_COOLDOWN
                if mag > 0:
                    p.dash_dx, p.dash_dy = ix, iy
                else:
                    p.dash_dx, p.dash_dy = math.cos(p.angle), math.sin(p.angle)
                self.events.append({"type": "dash", "playerId": p.player_id, "x": round(p.x, 1), "y": round(p.y, 1), "color": p.color})

            if p.dash_timer > 0:
                p.dash_timer = max(0.0, p.dash_timer - dt)
                p.vx = p.dash_dx * DASH_SPEED
                p.vy = p.dash_dy * DASH_SPEED
            else:
                speed = PLAYER_SPEED * (1.38 if p.speed_boost_timer > 0 else 1.0)
                p.vx = ix * speed
                p.vy = iy * speed

            p.x = clamp(p.x + p.vx * dt, PLAYER_RADIUS, ARENA_WIDTH - PLAYER_RADIUS)
            p.y = clamp(p.y + p.vy * dt, PLAYER_RADIUS, ARENA_HEIGHT - PLAYER_RADIUS)
            for obs in OBSTACLES:
                p.x, p.y, _ = circle_rect_push(p.x, p.y, PLAYER_RADIUS, obs)

            if p.input_shoot and p.fire_cooldown <= 0:
                self._fire_weapon(p)

            # Check powerup pickup
            remaining_pu: list[PowerUpState] = []
            for pu in self.powerups:
                if math.hypot(pu.x - p.x, pu.y - p.y) <= PLAYER_RADIUS + POWERUP_RADIUS:
                    if pu.kind == "heal":
                        p.hp = min(MAX_HP, p.hp + 40)
                    elif pu.kind == "shield":
                        p.shield = min(60, p.shield + 45)
                    elif pu.kind == "speed":
                        p.speed_boost_timer = 7.0
                    elif pu.kind == "triple":
                        p.triple_shot_timer = 8.0
                    elif pu.kind == "rapid":
                        p.rapid_fire_timer = 7.0
                    self.events.append({
                        "type": "powerup",
                        "playerId": p.player_id,
                        "kind": pu.kind,
                        "x": round(pu.x, 1),
                        "y": round(pu.y, 1),
                    })
                else:
                    remaining_pu.append(pu)
            self.powerups = remaining_pu

        # Update bullets
        surviving_bullets: list[BulletState] = []
        for b in self.bullets:
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.ttl -= dt
            if b.ttl <= 0 or b.x < 0 or b.x > ARENA_WIDTH or b.y < 0 or b.y > ARENA_HEIGHT:
                continue
            if any(circle_hits_rect(b.x, b.y, BULLET_RADIUS, obs) for obs in OBSTACLES):
                self.events.append({"type": "spark", "x": round(b.x, 1), "y": round(b.y, 1), "color": b.color})
                continue

            hit_player: PlayerState | None = None
            for p in self.players.values():
                if not p.alive or p.player_id == b.owner_id:
                    continue
                if math.hypot(p.x - b.x, p.y - b.y) <= PLAYER_RADIUS + BULLET_RADIUS:
                    hit_player = p
                    break

            if hit_player is None:
                surviving_bullets.append(b)
                continue

            # Apply damage (shield absorbs first)
            damage_left = BULLET_DAMAGE
            if hit_player.shield > 0:
                absorbed = min(hit_player.shield, damage_left)
                hit_player.shield -= absorbed
                damage_left -= absorbed
            hit_player.hp = max(0, hit_player.hp - damage_left)

            self.events.append({
                "type": "hit",
                "targetId": hit_player.player_id,
                "x": round(b.x, 1),
                "y": round(b.y, 1),
                "damage": BULLET_DAMAGE,
                "color": b.color,
            })

            if hit_player.hp <= 0:
                hit_player.alive = False
                hit_player.deaths += 1
                hit_player.streak = 0
                hit_player.respawn_timer = RESPAWN_TIME
                attacker = self.players.get(b.owner_id)
                attacker_name = attacker.name if attacker else "Arena"
                attacker_color = attacker.color if attacker else "#ffffff"
                if attacker and attacker.player_id != hit_player.player_id:
                    attacker.kills += 1
                    attacker.streak += 1
                    attacker.score += 100 + (attacker.streak - 1) * 25
                self.events.append({
                    "type": "kill",
                    "killerId": b.owner_id,
                    "killerName": attacker_name,
                    "killerColor": attacker_color,
                    "victimId": hit_player.player_id,
                    "victimName": hit_player.name,
                    "victimColor": hit_player.color,
                    "x": round(hit_player.x, 1),
                    "y": round(hit_player.y, 1),
                })

        self.bullets = surviving_bullets

        # Check win conditions
        top_player = max(self.players.values(), key=lambda p: (p.kills, p.score), default=None)
        if (top_player and top_player.kills >= SCORE_LIMIT) or self.time_left <= 0:
            self.phase = "gameover"
            self.gameover_timer = 7.0
            self.winner_name = top_player.name if top_player else "Nobody"
            self.events.append({
                "type": "gameover",
                "winner": self.winner_name,
                "text": f"Match complete! {self.winner_name} claims victory!",
                "color": top_player.color if top_player else "#00f5d4",
            })

    def build_snapshot(self) -> dict[str, Any]:
        sorted_players = sorted(
            self.players.values(),
            key=lambda p: (-p.kills, -p.score, p.deaths, p.name),
        )
        events = self.events[:]
        self.events.clear()
        return {
            "type": "state",
            "room": self.code,
            "hostId": self.host_id,
            "phase": self.phase,
            "timeLeft": round(self.time_left, 1),
            "gameoverTimer": round(max(0.0, self.gameover_timer), 1),
            "winner": self.winner_name,
            "scoreLimit": SCORE_LIMIT,
            "players": [p.to_dict() for p in sorted_players],
            "bullets": [b.to_dict() for b in self.bullets],
            "powerups": [pu.to_dict() for pu in self.powerups],
            "events": events,
        }

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead_ids: list[str] = []
        for cid, client in list(self.clients.items()):
            if client.closed:
                dead_ids.append(cid)
                continue
            await client.send_json(payload)
        for cid in dead_ids:
            self.remove_human(cid)

    async def _loop(self) -> None:
        dt = 1.0 / TICK_RATE
        try:
            while True:
                t0 = time.monotonic()
                if self.clients:
                    self.step(dt)
                    snapshot = self.build_snapshot()
                    await self.broadcast(snapshot)
                elif not self.is_public and (t0 - self._last_empty_at) > 45.0:
                    # Empty private rooms idle out cleanly
                    break
                elapsed = time.monotonic() - t0
                await asyncio.sleep(max(0.001, dt - elapsed))
        except asyncio.CancelledError:
            return


class ArenaServer:
    """Manages HTTP static serving, WebSocket connections, and game rooms."""

    def __init__(self, host: str = "0.0.0.0", port: int = 8765) -> None:
        self.host = host
        self.port = port
        self.rooms: dict[str, GameRoom] = {}
        self.client_counter = 1
        self._server: asyncio.AbstractServer | None = None
        # Ensure default public lobby exists with 2 bots ready for instant play
        public_room = GameRoom("ARENA1", is_public=True)
        public_room.add_bot()
        public_room.add_bot()
        self.rooms["ARENA1"] = public_room

    def _next_client_id(self) -> str:
        cid = f"p_{self.client_counter}"
        self.client_counter += 1
        return cid

    def _generate_room_code(self) -> str:
        chars = string.ascii_uppercase + "23456789"
        while True:
            code = "".join(random.choice(chars) for _ in range(5))
            if code not in self.rooms:
                return code

    def get_public_room_list(self) -> list[dict[str, Any]]:
        result = []
        for code, room in self.rooms.items():
            if room.human_count() > 0 or room.is_public:
                result.append({
                    "code": code,
                    "humans": room.human_count(),
                    "total": len(room.players),
                    "maxPlayers": MAX_PLAYERS_PER_ROOM,
                    "isPublic": room.is_public,
                })
        return result

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._handle_connection, self.host, self.port)
        sock = self._server.sockets[0]
        actual_port = int(sock.getsockname()[1])
        self.port = actual_port
        return actual_port

    async def serve_forever(self) -> None:
        if self._server is None:
            await self.start()
        assert self._server is not None
        async with self._server:
            await self._server.serve_forever()

    async def close(self) -> None:
        for room in list(self.rooms.values()):
            room.stop()
            for client in list(room.clients.values()):
                client.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _handle_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            raw_headers = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10.0)
        except Exception:
            writer.close()
            return

        header_lines = raw_headers.decode("utf-8", errors="replace").split("\r\n")
        if not header_lines or not header_lines[0]:
            writer.close()
            return

        request_parts = header_lines[0].split(" ")
        if len(request_parts) < 2:
            writer.close()
            return
        method, target = request_parts[0].upper(), request_parts[1]

        headers: dict[str, str] = {}
        for line in header_lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        if headers.get("upgrade", "").lower() == "websocket" and "sec-websocket-key" in headers:
            await self._handle_websocket(reader, writer, headers)
            return

        await self._handle_http(method, target, writer)

    async def _handle_http(self, method: str, target: str, writer: asyncio.StreamWriter) -> None:
        try:
            if method not in ("GET", "HEAD"):
                await self._send_http_response(writer, 405, "text/plain", b"Method Not Allowed")
                return

            parsed = urlparse(target)
            path = parsed.path

            if path == "/api/rooms":
                body = json.dumps({"rooms": self.get_public_room_list()}).encode("utf-8")
                await self._send_http_response(writer, 200, "application/json; charset=utf-8", body, head_only=(method == "HEAD"))
                return

            if path == "/health":
                await self._send_http_response(writer, 200, "application/json", b'{"ok":true}', head_only=(method == "HEAD"))
                return

            if path == "/":
                path = "/index.html"

            rel_path = path.lstrip("/")
            resolved = (PUBLIC_DIR / rel_path).resolve()
            if not str(resolved).startswith(str(PUBLIC_DIR.resolve())) or not resolved.is_file():
                await self._send_http_response(writer, 404, "text/plain", b"Not Found")
                return

            mime_type, _ = mimetypes.guess_type(str(resolved))
            content_type = mime_type or "application/octet-stream"
            if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
                content_type = f"{content_type}; charset=utf-8"

            data = resolved.read_bytes()
            await self._send_http_response(writer, 200, content_type, data, head_only=(method == "HEAD"))
        finally:
            try:
                writer.close()
            except OSError:
                pass

    async def _send_http_response(
        self,
        writer: asyncio.StreamWriter,
        status: int,
        content_type: str,
        body: bytes,
        head_only: bool = False,
    ) -> None:
        reasons = {200: "OK", 404: "Not Found", 405: "Method Not Allowed"}
        reason = reasons.get(status, "OK")
        header = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Cache-Control: no-store\r\n"
            "Connection: close\r\n\r\n"
        ).encode("utf-8")
        writer.write(header)
        if not head_only:
            writer.write(body)
        await writer.drain()

    async def _handle_websocket(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        headers: dict[str, str],
    ) -> None:
        key = headers["sec-websocket-key"]
        accept = base64.b64encode(hashlib.sha1((key + WEBSOCKET_GUID).encode("utf-8")).digest()).decode("ascii")
        handshake = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
        ).encode("utf-8")
        writer.write(handshake)
        await writer.drain()

        client = ClientConnection(self._next_client_id(), reader, writer)
        await client.send_json({
            "type": "welcome",
            "clientId": client.client_id,
            "arena": {"width": ARENA_WIDTH, "height": ARENA_HEIGHT, "obstacles": OBSTACLES},
            "rooms": self.get_public_room_list(),
        })

        try:
            while not client.closed:
                frame = await read_ws_frame(reader)
                if frame is None:
                    break
                opcode, payload = frame
                if opcode == 0x8:  # Close
                    break
                if opcode == 0x9:  # Ping
                    await client.send_pong(payload)
                    continue
                if opcode != 0x1:
                    continue

                try:
                    msg = json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(msg, dict):
                    await self._handle_client_message(client, msg)
        except Exception:
            pass
        finally:
            self._cleanup_client(client)

    def _cleanup_client(self, client: ClientConnection) -> None:
        if client.room_code and client.room_code in self.rooms:
            room = self.rooms[client.room_code]
            room.remove_human(client.client_id)
            if not room.is_public and room.human_count() == 0:
                room.stop()
                self.rooms.pop(room.code, None)
        client.close()

    async def _handle_client_message(self, client: ClientConnection, msg: dict[str, Any]) -> None:
        mtype = msg.get("type")

        if mtype == "list_rooms":
            await client.send_json({"type": "rooms", "rooms": self.get_public_room_list()})
            return

        if mtype == "ping":
            await client.send_json({"type": "pong", "t": msg.get("t", 0)})
            return

        if mtype == "join":
            action = msg.get("mode", "join")
            requested_code = str(msg.get("room", "ARENA1")).strip().upper()[:8]
            player_name = str(msg.get("name", "Pilot"))

            # Leave previous room if any
            if client.room_code and client.room_code in self.rooms:
                old_room = self.rooms[client.room_code]
                old_room.remove_human(client.client_id)
                if not old_room.is_public and old_room.human_count() == 0:
                    old_room.stop()
                    self.rooms.pop(old_room.code, None)

            if action == "create":
                code = self._generate_room_code()
                room = GameRoom(code, is_public=False)
                if msg.get("withBots", True):
                    room.add_bot()
                self.rooms[code] = room
            else:
                code = requested_code or "ARENA1"
                if code not in self.rooms:
                    room = GameRoom(code, is_public=False)
                    if msg.get("withBots", True):
                        room.add_bot()
                    self.rooms[code] = room
                room = self.rooms[code]

            if room.human_count() >= MAX_PLAYERS_PER_ROOM:
                await client.send_json({"type": "error", "message": f"Room {room.code} is full."})
                return

            # If bots fill slots and room is full, swap one bot out for human
            if len(room.players) >= MAX_PLAYERS_PER_ROOM:
                room.remove_bot()

            player = room.add_human(client, player_name)
            await client.send_json({
                "type": "joined",
                "room": room.code,
                "playerId": player.player_id,
                "arena": {"width": ARENA_WIDTH, "height": ARENA_HEIGHT, "obstacles": OBSTACLES},
            })
            return

        if mtype == "leave":
            self._cleanup_client_from_room_only(client)
            await client.send_json({"type": "left", "rooms": self.get_public_room_list()})
            return

        room = self.rooms.get(client.room_code or "")
        if room is None or client.player_id is None:
            return
        player = room.players.get(client.player_id)
        if player is None:
            return

        if mtype == "input":
            player.input_up = bool(msg.get("up", False))
            player.input_down = bool(msg.get("down", False))
            player.input_left = bool(msg.get("left", False))
            player.input_right = bool(msg.get("right", False))
            player.input_shoot = bool(msg.get("shoot", False))
            if msg.get("dash"):
                player.input_dash = True
            angle = msg.get("angle")
            if isinstance(angle, (int, float)) and math.isfinite(angle):
                player.angle = float(angle)
            return

        if mtype == "add_bot":
            if room.add_bot() is None:
                await client.send_json({"type": "error", "message": "Room is at maximum capacity (8 fighters)."})
            return

        if mtype == "remove_bot":
            room.remove_bot()
            return

        if mtype == "reset_match":
            room.reset_match()
            return

        if mtype == "chat":
            text = "".join(ch for ch in str(msg.get("text", "")).strip() if ch.isprintable())[:120]
            if text:
                await room.broadcast({
                    "type": "chat",
                    "sender": player.name,
                    "color": player.color,
                    "text": text,
                })

    def _cleanup_client_from_room_only(self, client: ClientConnection) -> None:
        if client.room_code and client.room_code in self.rooms:
            room = self.rooms[client.room_code]
            room.remove_human(client.client_id)
            if not room.is_public and room.human_count() == 0:
                room.stop()
                self.rooms.pop(room.code, None)


def main() -> None:
    port = int(os.environ.get("PORT", "8765"))
    server = ArenaServer(host="0.0.0.0", port=port)
    print(f"Neon Arena multiplayer server listening on http://localhost:{port}")
    try:
        asyncio.run(server.serve_forever())
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
