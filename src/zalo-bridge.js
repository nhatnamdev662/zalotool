import express from "express";
import { Zalo, LoginQRCallbackEventType } from "zca-js";

const app = express();
app.use(express.json());

const PORT = process.env.ZALO_BRIDGE_PORT || 3456;
const zalo = new Zalo();
let currentApi = null;

// ─── Health ───
app.get("/health", (_req, res) => {
  res.json({ status: "ok", authenticated: !!currentApi, profile: "default" });
});

// ─── QR Login (blocking) ───
app.post("/login", async (_req, res) => {
  try {
    if (currentApi) return res.json({ status: "already_logged_in" });
    let loginError = null;

    const login = zalo.loginQR(undefined, (event) => {
      if (event.type === LoginQRCallbackEventType.GotLoginInfo) {
        currentApi = event.data.api;
      } else if (event.type === LoginQRCallbackEventType.QRCodeExpired) {
        loginError = "QR expired";
      } else if (event.type === LoginQRCallbackEventType.QRCodeDeclined) {
        loginError = "QR declined";
      }
    });

    await Promise.race([
      login,
      new Promise((_, rej) => setTimeout(() => rej(new Error("Timeout")), 120000)),
    ]);

    res.json(currentApi ? { status: "logged_in" } : { status: "error", error: loginError || "Failed" });
  } catch (err) {
    res.json({ status: "error", error: err.message });
  }
});

// ─── QR Login (non-blocking: returns QR image) ───
app.post("/login/start", (_req, res) => {
  if (currentApi) return res.json({ status: "already_logged_in" });

  let qrDataUrl = null;
  let loginError = null;
  let resolved = false;

  const login = zalo.loginQR(undefined, (event) => {
    if (resolved) return;
    switch (event.type) {
      case LoginQRCallbackEventType.QRCodeGenerated:
        qrDataUrl = event.data.image.startsWith("data:image")
          ? event.data.image
          : `data:image/png;base64,${event.data.image}`;
        break;
      case LoginQRCallbackEventType.QRCodeExpired:
        loginError = "QR expired";
        resolved = true;
        break;
      case LoginQRCallbackEventType.QRCodeDeclined:
        loginError = "QR declined";
        resolved = true;
        break;
      case LoginQRCallbackEventType.GotLoginInfo:
        currentApi = event.data.api;
        resolved = true;
        break;
    }
  });

  const poll = () => {
    if (qrDataUrl) return res.json({ status: "qr_ready", qr: qrDataUrl });
    if (loginError) return res.json({ status: "error", error: loginError });
    setTimeout(poll, 200);
  };
  poll();

  setTimeout(() => { if (!resolved) loginError = loginError || "Timeout"; }, 120000);
});

// ─── Login status ───
app.get("/login/status", (_req, res) => {
  if (currentApi) return res.json({ status: "logged_in" });
  res.json({ status: "waiting_scan" });
});

// ─── Logout ───
app.post("/logout", (_req, res) => {
  try {
    if (currentApi?.listener) currentApi.listener.stop();
    currentApi = null;
    res.json({ status: "logged_out" });
  } catch (err) {
    res.json({ status: "error", error: err.message });
  }
});

// ─── Me ───
app.get("/me", async (_req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  try { res.json(await currentApi.fetchAccountInfo()); }
  catch (err) { res.json({ error: err.message }); }
});

// ─── Friends ───
app.get("/friends", async (_req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  try {
    const friends = await currentApi.getAllFriends();
    res.json(friends.map((f) => ({
      userId: f.uidFromServer || f.userId,
      displayName: f.displayName || f.zaloName || f.username,
      avatar: f.avatar,
    })));
  } catch (err) { res.json({ error: err.message }); }
});

// ─── Groups ───
app.get("/groups", async (_req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  try { res.json(await currentApi.getAllGroups()); }
  catch (err) { res.json({ error: err.message }); }
});

// ─── Group info ───
app.get("/groups/:id", async (req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  try { res.json(await currentApi.getGroupInfo(req.params.id)); }
  catch (err) { res.json({ error: err.message }); }
});

// ─── Send message ───
app.post("/send", async (req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  const { threadId, message, msgType } = req.body;
  if (!threadId || !message) return res.json({ error: "threadId & message required" });
  try {
    const result = await currentApi.sendMessage({ msg: message, attachments: [] }, threadId, msgType || "user");
    res.json({ success: true, messageId: result });
  } catch (err) { res.json({ error: err.message }); }
});

// ─── Send image ───
app.post("/send-image", async (req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  const { threadId, imageUrl, msgType } = req.body;
  if (!threadId || !imageUrl) return res.json({ error: "threadId & imageUrl required" });
  try {
    const result = await currentApi.sendMessage({ msg: "", attachments: [imageUrl] }, threadId, msgType || "user");
    res.json({ success: true, messageId: result });
  } catch (err) { res.json({ error: err.message }); }
});

// ─── Send link ───
app.post("/send-link", async (req, res) => {
  if (!currentApi) return res.json({ error: "Not authenticated" });
  const { threadId, url, msgType } = req.body;
  if (!threadId || !url) return res.json({ error: "threadId & url required" });
  try {
    const result = await currentApi.sendLink({ url }, threadId, msgType || "user");
    res.json({ success: true, messageId: result });
  } catch (err) { res.json({ error: err.message }); }
});

// ─── Auto-start listener when API ready ───
setInterval(() => {
  if (currentApi?.listener && !currentApi._started) {
    try {
      currentApi.listener.start({ retryOnClose: false });
      currentApi._started = true;
    } catch (e) {}
  }
}, 2000);

app.listen(PORT, () => {
  console.log(`Zalo Bridge running on http://localhost:${PORT}`);
});
