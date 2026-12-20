import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { JSDOM } from "jsdom";
import { parseInvite } from "../src/api.js";

function loadBundle(w) {
  const script = w.document.querySelector("script[src]").getAttribute("src");
  w.eval(readFileSync("../out" + script, "utf8"));
}

test("event links preserve guest and member modes", () => {
  assert.deepEqual(parseInvite("https://example.org/?join=a123b456"), {
    join: true,
    code: "A123B456",
  });
  assert.deepEqual(parseInvite("https://example.org/?find=A123B456"), {
    join: false,
    code: "A123B456",
  });
  assert.deepEqual(parseInvite(" /?find=%20a1b2c3d4%20 "), {
    join: false,
    code: "A1B2C3D4",
  });
  assert.throws(() => parseInvite("bad code"));
});
test("generated HTML loads versioned JavaScript and CSS", (t) => {
  const dom = new JSDOM(readFileSync("../out/index.html", "utf8"));
  t.after(() => dom.window.close());
  const doc = dom.window.document;
  const script = doc.querySelector("script[src]").getAttribute("src");
  const style = doc.querySelector("link[rel=stylesheet]").getAttribute("href");
  assert.match(script, /^\/main-[A-Z0-9]+\.js$/);
  assert.match(style, /^\/main-[A-Z0-9]+\.css$/);
  assert.ok(readFileSync("../out" + script).length);
  assert.ok(readFileSync("../out" + style).length);
  assert.deepEqual(readFileSync("../out/main.js"), readFileSync("../out" + script));
  assert.deepEqual(readFileSync("../out/main.css"), readFileSync("../out" + style));
});
test("built web app opens registration and a guest event", async (t) => {
  const dom = new JSDOM(readFileSync("../out/index.html", "utf8"), {
    url: "http://localhost:8000/",
    runScripts: "outside-only",
  });
  const w = dom.window,
    doc = w.document;
  t.after(() => w.close());
  w.HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  const requests = [];
  w.fetch = async (path, options) => {
    requests.push(path);
    const result =
      path === "/api/auth"
        ? { token: "test" }
        : path.endsWith("/access")
          ? null
          : {
              code: "1234ABCD",
              name: "Snow Party",
              state: "Upcoming",
              photos: [],
            };
    return { ok: true, json: async () => result };
  };
  w.WebSocket = class {
    close() {}
  };
  loadBundle(w);
  async function waitFor(selector) {
    for (let i = 0; i < 60; i++) {
      const el = doc.querySelector(selector);
      if (el) return el;
      await new Promise((resolve) => setTimeout(resolve, 10));
    }
    throw Error("Missing " + selector + " " + doc.body.textContent);
  }
  const create = await waitFor("nav button:last-child");
  create.click();
  const signup = await waitFor("dialog form button.text");
  signup.click();
  await waitFor("dialog input[name=name]");
  doc.querySelector("button.close").click();
  await new Promise((resolve) => setTimeout(resolve, 10));
  doc.querySelector(".code input").value = "1234ABCD";
  doc.querySelector(".code button").click();
  await waitFor("dialog input[name=passcode]");
  doc.querySelector("dialog form button").click();
  const title = await waitFor(".dash h1");
  assert.equal(title.textContent, "Snow Party");
  assert.deepEqual(requests, [
    "/api/auth",
    "/api/events/1234ABCD/access",
    "/api/events/1234ABCD",
  ]);
});

for (const join of [false, true]) {
  const mode = join ? "join" : "find";
  test(`switching to ${mode} preserves a corrected event code`, async (t) => {
    const initialMode = join ? "find" : "join";
    const dom = new JSDOM(readFileSync("../out/index.html", "utf8"), {
      url: `http://localhost:8000/?${initialMode}=DEADBEEF`,
      runScripts: "outside-only",
    });
    const w = dom.window;
    const doc = w.document;
    t.after(() => w.close());
    w.HTMLDialogElement.prototype.showModal = function () {
      this.open = true;
    };
    if (join) w.localStorage.session = "member-token";
    const requests = [];
    w.fetch = async (path, options) => {
      requests.push([path, options.method]);
      if (path.includes("DEADBEEF")) {
        return {
          ok: false,
          status: 404,
          json: async () => ({ detail: "Event not found or expired. Check the code." }),
        };
      }
      let result;
      if (path === "/api/auth") {
        result = { token: "guest" };
      } else if (path === "/api/me") {
        result = { name: "Member", events: [] };
      } else if (path.endsWith("/access")) {
        assert.equal(JSON.parse(options.body).join, join);
        assert.equal(options.headers.Authorization, join ? "Bearer member-token" : "Bearer guest");
        result = null;
      } else {
        result = {
          code: "A1B2C3D4",
          name: "Current event",
          state: "Live",
          member: join,
          photos: [],
        };
      }
      return { ok: true, json: async () => result };
    };
    w.WebSocket = class { close() {} };
    loadBundle(w);
    async function waitFor(selector) {
      for (let i = 0; i < 60; i++) {
        const element = doc.querySelector(selector);
        if (element) return element;
        await new Promise((resolve) => setTimeout(resolve, 10));
      }
      throw Error("Missing " + selector + " " + doc.body.textContent);
    }
    const input = await waitFor("dialog input[name=code]");
    const setValue = Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set;
    setValue.call(input, `https://example.org/?${mode}=a1b2c3d4`);
    input.dispatchEvent(new w.Event("input", { bubbles: true }));
    doc.querySelector("dialog form button.text").click();
    await new Promise((resolve) => setTimeout(resolve, 20));
    doc.querySelector("dialog form button").click();
    for (let i = 0; i < 60 && w.location.search !== `?${mode}=A1B2C3D4`; i++) {
      await new Promise((resolve) => setTimeout(resolve, 10));
    }
    assert.equal(doc.querySelector(".dash h1").textContent, "Current event");
    if (!join) assert.equal(doc.querySelector("dialog h1").textContent, "Take a selfie");
    else assert.equal(doc.querySelector("dialog"), null);
    assert.equal(w.location.search, `?${mode}=A1B2C3D4`);
    assert.deepEqual(requests, [
      join ? ["/api/me", "GET"] : ["/api/auth", "POST"],
      ["/api/events/A1B2C3D4/access", "POST"],
      ["/api/events/A1B2C3D4", "GET"],
    ]);
  });
}
