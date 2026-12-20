import { useState, useCallback, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { Plus, ArrowRight } from "lucide-react";
import { api, parseInvite } from "./api";
import { Home } from "./components/Home";
import { Camera } from "./components/Camera";
import { Dialog, EventForm, Share } from "./components/Forms";
import { Gallery } from "./components/Gallery";
import "./style.css";

function App() {
  const [user, setUser] = useState({}),
    [album, setAlbum] = useState(null);
  const [dialog, setDialog] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [tab, setTab] = useState("All"),
    [code, setCode] = useState("");
  const afterAuth = useRef("");
  function show(title = "") {
    setError("");
    setDialog(title);
  }
  async function run(task) {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      await task();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  function invite(value) {
    try {
      const invitation = parseInvite(value);
      setCode(invitation.code);
      show(invitation.join ? "Join event" : "Find photos");
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    if (location.search) invite(location.href);
    if (localStorage.session)
      api("me")
        .then(setUser)
        .catch((err) => setError(err.message));
  }, []);
  const current = album?.code;
  const refresh = useCallback(async () => {
    const updated = await api("events/" + current);
    setAlbum((previous) => (previous?.code === current ? updated : previous));
  }, [current]);
  async function open(code, find = false) {
    const event = await api("events/" + code);
    setAlbum(event);
    setTab(find || !event.member ? "My matches" : "All");
    show(find && event.state !== "Upcoming" ? "Take a selfie" : "");
  }
  async function home() {
    setAlbum(null);
    show();
    history.replaceState(null, "", location.pathname);
    setUser(localStorage.session ? await api("me") : {});
  }
  function signIn(next = "") {
    afterAuth.current = next;
    show("Sign in");
  }
  async function authenticate(fields) {
    const mode = dialog === "Create account" ? "signup" : "login";
    localStorage.session = (await api("auth", { ...fields, mode })).token;
    setUser(await api("me"));
    show(afterAuth.current);
  }
  async function access(fields) {
    const join = dialog === "Join event";
    const { code: eventCode } = parseInvite(fields.code);
    setCode(eventCode);
    if (join && !user.name) {
      signIn("Join event");
      return;
    }
    if (!localStorage.session)
      localStorage.session = (await api("auth", { mode: "guest" })).token;
    await api("events/" + eventCode + "/access", {
      join,
      passcode: fields.passcode,
    });
    await open(eventCode, !join);
    const params = new URLSearchParams(location.search);
    if (params.has("find") || params.has("join")) {
      params.delete("find");
      params.delete("join");
      params.set(join ? "join" : "find", eventCode);
      history.replaceState(
        null,
        "",
        location.pathname + "?" + params + location.hash,
      );
    }
  }
  const submit = (handler) => (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    run(() => handler(data));
  };
  const signup = dialog === "Create account";
  return (
    <main>
      <header>
        <button className="text brand" onClick={() => run(home)}>
          <img alt="" src="/logo.svg" />
          PhotoLelo
        </button>
        <nav>
          {user.name ? (
            <button
              className="text"
              onClick={() =>
                run(async () => {
                  await api("logout", {});
                  localStorage.removeItem("session");
                  await home();
                })
              }
            >
              Sign out
            </button>
          ) : (
            <button className="text" onClick={() => signIn()}>
              Sign in
            </button>
          )}
          <button
            onClick={() =>
              user.name ? show("Create event") : signIn("Create event")
            }
          >
            <Plus />
            Create event
          </button>
        </nav>
      </header>
      {!dialog && error && <p role="alert">{error}</p>}
      {album ? (
        <Gallery
          key={album.code}
          {...{ album, show, run, busy, home, tab, setTab, refresh }}
        />
      ) : user.name ? (
        <section className="dash">
          <h1>Your events</h1>
          <div className="row">
            <button
              onClick={() => {
                setCode("");
                show("Join event");
              }}
            >
              Join event
            </button>
            <button className="outline" onClick={() => show("Scan QR code")}>
              Scan QR code
            </button>
          </div>
          {user.events.map((event) => (
            <button
              key={event.code}
              className="event"
              onClick={() => run(() => open(event.code))}
            >
              <span>
                {event.name}
                <small>
                  {event.day} · {event.state}
                  {event.admin ? " · Organizer" : ""}
                </small>
              </span>
              <ArrowRight />
            </button>
          ))}
          {!user.events.length && (
            <p>Create an event or join one with your invitation code.</p>
          )}
        </section>
      ) : (
        <Home invite={invite} scan={() => show("Scan QR code")} />
      )}
      {dialog && (
        <Dialog
          key={dialog}
          title={dialog}
          close={() => show()}
          busy={busy}
          error={error}
        >
          {(signup || dialog === "Sign in") && (
            <form onSubmit={submit(authenticate)}>
              {signup && (
                <label>
                  Name
                  <input name="name" required />
                </label>
              )}
              <label>
                Email
                <input type="email" name="email" required />
              </label>
              <label>
                Password
                <input type="password" name="password" required minLength={8} />
              </label>
              <button disabled={busy}>{dialog}</button>
              <button
                className="text"
                type="button"
                onClick={() => show(signup ? "Sign in" : "Create account")}
              >
                {signup ? "Sign in instead" : "Create account"}
              </button>
            </form>
          )}
          {["Find photos", "Join event"].includes(dialog) && (
            <form onSubmit={submit(access)}>
              <label>
                Event code
                <input
                  name="code"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  required
                />
              </label>
              <label>
                Passcode (if required)
                <input name="passcode" type="password" />
              </label>
              <button disabled={busy}>{dialog}</button>
              <button
                type="button"
                className="text"
                onClick={() =>
                  show(dialog === "Find photos" ? "Join event" : "Find photos")
                }
              >
                {dialog === "Find photos"
                  ? "Join and upload"
                  : "Only find my photos"}
              </button>
            </form>
          )}
          {["Event settings", "Create event"].includes(dialog) && (
            <EventForm
              event={dialog === "Event settings" ? album : undefined}
              submit={(data) =>
                run(async () => {
                  const result = await api(
                    dialog === "Event settings"
                      ? "events/" + current + "/settings"
                      : "events",
                    data,
                  );
                  await open(result.code);
                })
              }
            />
          )}
          {dialog === "Share event" && <Share code={current} />}
          {dialog === "Scan QR code" && (
            <Camera scan run={run} busy={busy} done={invite} />
          )}
          {dialog === "Take a selfie" && (
            <Camera
              code={current}
              run={run}
              busy={busy}
              done={async () => {
                await refresh();
                setTab("My matches");
                show();
              }}
            />
          )}
        </Dialog>
      )}
      <footer>PhotoLelo · Private event galleries</footer>
    </main>
  );
}
createRoot(document.getElementById("root")).render(<App />);
