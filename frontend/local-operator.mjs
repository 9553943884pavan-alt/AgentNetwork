// Only this loopback listener can enable the test runner. next start never sets the flag.
import { createServer } from "node:http";
import { isAbsolute } from "node:path";
import next from "next";

const hostname = "127.0.0.1";
const port = Number(process.argv[2] ?? 3000);
if (process.env.AN_ROLE !== "operator" || !isAbsolute(process.env.LAB_PYTHON ?? "")) {
  throw Error("Operator mode requires an absolute LAB_PYTHON path.");
}
globalThis.anLocalOperator = true;
const app = next({ dev: false, hostname, port });
await app.prepare();
const handle = app.getRequestHandler();
createServer((req, res) => {
  // Inspect the actual peer and raw headers before Next adds forwarding metadata.
  if (
    req.socket.remoteAddress !== hostname ||
    req.headers.host !== hostname + ":" + port ||
    Object.keys(req.headers).some((h) => /^(forwarded$|x-forwarded-|x-real-ip$|via$)/.test(h))
  ) {
    res.writeHead(403).end();
    return;
  }
  return handle(req, res);
}).listen(port, hostname, () => console.log("Local operator at http://" + hostname + ":" + port));
