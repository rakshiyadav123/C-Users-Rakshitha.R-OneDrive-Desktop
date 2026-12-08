# NEON ARENA — Live Web Multiplayer Game

A fast-paced, top-down 2D cyber-arena multiplayer shooter built with HTML5 Canvas, WebSockets, Web Audio API, and a **zero-dependency Python 3.13** authoritative game server.

## Features
- **Real-time Multiplayer Rooms**: Join the public `ARENA1` lobby or create a private room code and share the link across browser tabs or devices on your LAN.
- **Zero External Dependencies**: Uses only Python 3.13's built-in `asyncio` standard library for HTTP static file serving and RFC 6455 WebSockets.
- **Optional AI Bots**: Toggle AI bots on room creation or add/remove bots live mid-match via the HUD (`+ Bot` / `- Bot`).
- **Combat & Power-ups**:
  - **WASD / Arrow Keys**: Move
  - **Mouse**: Aim & **Left-Click / Space**: Fire
  - **Shift / Right-Click**: Tactical Dash
  - **Enter**: In-room text chat
  - Arena pickups: **Heal (`+`)**, **Shield (`S`)**, **Speed Boost (`>>`)**, **Triple Shot (`3X`)**, and **Rapid Fire (`R`)**.

## How to Run

1. Start the server:
   ```powershell
   python server.py
   ```
   *(Optional custom port: `$env:PORT=9000; python server.py`)*

2. Open your browser to:
   - `http://localhost:8765`
   - Open a second browser tab (or another device on your local network using your PC's LAN IP) and enter the same room code to battle in real time!

## Running Automated Tests

```powershell
python -m unittest discover -s tests -v
```
