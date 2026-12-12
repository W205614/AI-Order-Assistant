import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { resolve, join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const staticRoot = join(root, "java-gateway/src/main/resources/static");
function main() {
  let count = 0;
  for (const file of readdirSync(join(staticRoot, "assets")).filter((f) =>
    f.endsWith(".js"),
  )) {
    const source = readFileSync(join(staticRoot, "assets", file), "utf8");
    for (const [, relative] of source.matchAll(/from\s*['"](\.[^'"]+)['"]/g)) {
      // Every added module participates in this loop; verify its local imports
      // resolve as well, so a moved controller cannot silently ship a 404.
      readFileSync(resolve(staticRoot, "assets", relative), "utf8");
    }
    execFileSync(process.execPath, ["--input-type=module", "--check"], { input: source });
    count++;
    if (/localStorage.*token|sessionStorage.*token|innerHTML\s*=/.test(source))
      throw new Error("Unsafe credential or HTML sink: " + file);
  }
  const pages = readdirSync(staticRoot, { recursive: true }).filter((file) => file.endsWith(".html"));
  for (const page of pages) {
    const source = readFileSync(join(staticRoot, page), "utf8");
    for (const [, path] of source.matchAll(/(?:src|href)=["'](\/assets\/[^"'?#]+)/g)) {
      readFileSync(join(staticRoot, path));
    }
    if (/\son\w+\s*=/.test(source)) throw new Error("Inline handler: " + page);
    for (const script of source.matchAll(
      /<script\b([^>]*)>([\s\S]*?)<\/script\b[^>]*>/gi,
    )) {
      if (
        (!script[1].includes('type="module"') &&
          !script[1].includes('src="/assets/vendor/qrcodegen.js"')) ||
        !script[1].includes("src=") ||
        script[2].trim()
      )
        throw new Error("Inline script: " + page);
    }
  }
  const vendor = readFileSync(join(staticRoot, "assets/vendor/qrcodegen.js"));
  if (createHash("sha256").update(vendor).digest("hex") !==
      "2511bc17f40a3c41d4a0578995db956b38997334d3d20113a5d4dc5c49c69480")
    throw new Error("Vendored QR distribution changed; review its source and recorded digest");
  execFileSync(process.execPath, ["--check", join(staticRoot, "assets/vendor/qrcodegen.js")], { stdio: "pipe" });
  console.log(
    count + " JavaScript modules and " + pages.length + " pages passed syntax/CSP checks.",
  );
}

main();
