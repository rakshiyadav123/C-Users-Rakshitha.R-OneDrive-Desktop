let currentBooking = null;
const $ = id => document.getElementById(id);
function say(text) {
  if (!("speechSynthesis" in window)) {
    $("voiceStatus").textContent = "Speech output is not supported in this browser.";
    return;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "en-IN";
  utterance.rate = 0.95;
  utterance.onerror = e => $("voiceStatus").textContent = "Speaker error: " + e.error;
  window.speechSynthesis.speak(utterance);
}
$("speakBtn").addEventListener("click", () => say("Welcome to Smart KSRTC Ticketing System. Speaker test successful."));
$("voiceBtn").addEventListener("click", () => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    $("voiceStatus").textContent = "Voice recognition is not supported. Try the latest Google Chrome or Microsoft Edge.";
    say("Voice recognition is not supported in this browser.");
    return;
  }
  const rec = new SpeechRecognition();
  rec.lang = "en-IN"; rec.interimResults = false; rec.maxAlternatives = 1;
  $("voiceStatus").textContent = "Listening… Say: passenger name, from [place], to [place].";
  rec.onresult = event => {
    const phrase = event.results[0][0].transcript;
    $("voiceStatus").textContent = "Heard: " + phrase;
    // Basic dictation into the first empty journey fields; user can review/edit.
    if (!$("passenger").value) $("passenger").value = phrase;
    say("I heard " + phrase + ". Please check the details on the screen.");
  };
  rec.onerror = event => $("voiceStatus").textContent = "Microphone/voice error: " + event.error + ". Check browser microphone permission.";
  rec.onend = () => $("voiceStatus").textContent += " Listening ended.";
  rec.start();
});
$("paymentBtn").addEventListener("click", async () => {
  const origin = $("origin").value.trim(), destination = $("destination").value.trim();
  if (!origin || !destination) { alert("Enter both boarding point and destination."); return; }
  const res = await fetch("/api/create-payment", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({amount:$("amount").value})
  });
  const data = await res.json();
  if (!res.ok) { alert(data.error || "Could not create QR"); return; }
  currentBooking = data;
  $("paymentQr").src = data.qr_data_url;
  $("paymentAmount").textContent = "₹" + Number(data.amount).toFixed(2);
  $("bookingId").textContent = data.booking_id;
  $("paymentPanel").classList.remove("hidden");
  $("ticketPanel").classList.add("hidden");
  say("Payment QR generated. Please scan it using your UPI application. This is a demonstration and payment is not verified.");
});
$("demoConfirmBtn").addEventListener("click", async () => {
  if (!currentBooking) return;
  const res = await fetch("/api/demo-confirm-payment", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({
      booking_id:currentBooking.booking_id, amount:currentBooking.amount,
      passenger:$("passenger").value.trim() || "Passenger",
      origin:$("origin").value.trim(), destination:$("destination").value.trim()
    })
  });
  const data = await res.json();
  if (!res.ok) { alert(data.error || "Could not create demo ticket"); return; }
  const t = data.ticket;
  $("ticketDetails").innerHTML = `<div class="ticket"><b>Ticket:</b> ${t.ticket_id}<br><b>Passenger:</b> ${escapeHtml(t.passenger)}<br><b>Route:</b> ${escapeHtml(t.origin)} → ${escapeHtml(t.destination)}<br><b>Fare:</b> ₹${t.amount_inr.toFixed(2)}<br><b>Payment:</b> NOT VERIFIED — DEMO ONLY</div>`;
  $("ticketQr").src = data.ticket_qr_url;
  $("ticketPanel").classList.remove("hidden");
  say("A demonstration ticket has been generated. Payment is not verified. This ticket is not valid for travel.");
});
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
