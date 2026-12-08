# Smart KSRTC Ticketing System — Combined Starter

This is a **starter/demo project**, not a modified copy of your existing `smart_ksrtc` source.

## Included
- Flask web application
- Passenger and journey form
- UPI payment-intent QR generation
- Demo ticket generation and ticket QR
- Browser voice input (Web Speech API, where supported)
- Browser speaker output (speech synthesis)
- Health endpoint at `/health`

## Important payment limitation
The UPI QR generated here is only a payment request. The app does **not** receive or verify a real bank/UPI payment. The demo button deliberately creates a ticket marked `NOT VERIFIED`. Do not use it for real passengers or travel.

For real payments, select a payment provider (for example, Razorpay or another provider that supports your required UPI QR flow), create the QR/order on the server, verify provider-signed webhook/API payment status on the server, and issue a ticket only after a verified successful/captured payment. Never trust a browser button, screenshot, UPI app screen, or client-supplied status as proof of payment. Keep API secrets in environment variables and never commit them.

## Run on Windows / VS Code

Open this folder in VS Code, then in Terminal run:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in Chrome or Edge.

If PowerShell blocks activation, run this once in that terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

## Voice and speaker troubleshooting
- Use the latest Chrome or Edge.
- Allow microphone permission for `http://127.0.0.1:5000`.
- Check Windows Settings → System → Sound and choose the correct output device.
- Increase volume and ensure the browser tab is not muted.
- Speech recognition may require internet and browser support.
- The app uses browser speech synthesis for output; it does not directly select or control an external bus speaker.
- For an actual external speaker, connect it to the laptop and set it as the Windows output device.

## Existing project integration
To repair your original voice assistant and integrate the verified UPI gateway into your existing project, provide your original `smart_ksrtc` project as a ZIP. This starter cannot infer or preserve code that was not supplied.
