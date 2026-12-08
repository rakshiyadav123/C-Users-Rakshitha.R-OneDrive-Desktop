"""Automated unit and integration tests for the Neon Arena multiplayer server."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server


def encode_client_ws_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    """Encode a masked client-to-server WebSocket frame per RFC 6455."""
    mask_key = os.urandom(4)
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(mask_key)
    masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
    return bytes(header) + masked


async def read_server_ws_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    b1, b2 = await reader.readexactly(2)
    opcode = b1 & 0x0F
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack("!H", await reader.readexactly(2))[0]
    elif length == 127:
        length = struct.unpack("!Q", await reader.readexactly(8))[0]
    payload = await reader.readexactly(length) if length > 0 else b""
    return opcode, payload


async def connect_ws_client(port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter, dict]:
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
    req = (
        f"GET /ws HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{port}\r\n"
        f"Upgrade: websocket\r\n"
        f"Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {ws_key}\r\n"
        f"Sec-WebSocket-Version: 13\r\n\r\n"
    ).encode("utf-8")
    writer.write(req)
    await writer.drain()
    handshake = await reader.readuntil(b"\r\n\r\n")
    assert b"101 Switching Protocols" in handshake
    opcode, payload = await read_server_ws_frame(reader)
    assert opcode == 0x1
    welcome = json.loads(payload.decode("utf-8"))
    return reader, writer, welcome


class TestArenaPhysics(unittest.TestCase):
    def test_circle_rect_push_separates_overlapping_player(self) -> None:
        obs = {"x": 100, "y": 100, "w": 50, "h": 50}
        x, y, hit = server.circle_rect_push(95.0, 125.0, 20.0, obs)
        self.assertTrue(hit)
        self.assertLessEqual(x, 80.001)
        self.assertAlmostEqual(y, 125.0)

    def test_bullet_hit_reduces_hp_and_awards_kill(self) -> None:
        room = server.GameRoom("TEST1")
        p1 = server.PlayerState("p1", "Alpha", "#00f5d4", 200.0, 200.0)
        p2 = server.PlayerState("p2", "Bravo", "#ff4d8d", 260.0, 200.0, hp=25)
        room.players["p1"] = p1
        room.players["p2"] = p2
        room.bullets.append(
            server.BulletState("b1", "p1", "#00f5d4", 240.0, 200.0, 740.0, 0.0)
        )
        room.step(0.03)
        self.assertFalse(p2.alive)
        self.assertEqual(p1.kills, 1)
        self.assertEqual(p2.deaths, 1)


class TestMultiplayerServer(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.srv = server.ArenaServer(host="127.0.0.1", port=0)
        self.port = await self.srv.start()

    async def asyncTearDown(self) -> None:
        await self.srv.close()

    async def test_http_serves_index_and_rooms_api(self) -> None:
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        writer.write(b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n")
        await writer.drain()
        response = await reader.read()
        writer.close()
        self.assertIn(b"200 OK", response)
        self.assertIn(b"NEON", response)

        reader2, writer2 = await asyncio.open_connection("127.0.0.1", self.port)
        writer2.write(b"GET /api/rooms HTTP/1.1\r\nHost: localhost\r\n\r\n")
        await writer2.drain()
        api_resp = await reader2.read()
        writer2.close()
        self.assertIn(b"ARENA1", api_resp)

    async def test_two_clients_join_room_and_receive_state(self) -> None:
        r1, w1, welcome1 = await connect_ws_client(self.port)
        r2, w2, welcome2 = await connect_ws_client(self.port)
        try:
            self.assertEqual(welcome1["type"], "welcome")
            self.assertEqual(welcome2["type"], "welcome")

            join1 = json.dumps({"type": "join", "mode": "create", "name": "Alice", "withBots": False}).encode("utf-8")
            w1.write(encode_client_ws_frame(join1))
            await w1.drain()

            # Read until "joined"
            joined1 = None
            for _ in range(5):
                _, pl = await asyncio.wait_for(read_server_ws_frame(r1), timeout=2.0)
                msg = json.loads(pl.decode("utf-8"))
                if msg.get("type") == "joined":
                    joined1 = msg
                    break
            self.assertIsNotNone(joined1)
            room_code = joined1["room"]

            join2 = json.dumps({"type": "join", "mode": "join", "room": room_code, "name": "Bob"}).encode("utf-8")
            w2.write(encode_client_ws_frame(join2))
            await w2.drain()

            # Verify client 2 receives state containing both Alice and Bob
            found_both = False
            for _ in range(15):
                _, pl = await asyncio.wait_for(read_server_ws_frame(r2), timeout=2.0)
                msg = json.loads(pl.decode("utf-8"))
                if msg.get("type") == "state":
                    names = {p["name"] for p in msg["players"]}
                    if {"Alice", "Bob"}.issubset(names):
                        found_both = True
                        break
            self.assertTrue(found_both)
        finally:
            w1.close()
            w2.close()


if __name__ == "__main__":
    unittest.main()
