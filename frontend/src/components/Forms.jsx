import { useRef, useEffect } from "react";
import { X } from "lucide-react";
export function Dialog({ title, close, children, busy, error }) {
  const dialog = useRef(null);
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <button
        className="close text"
        aria-label="Close"
        disabled={busy}
        onClick={close}
      >
        <X />
      </button>
      <h1>{title}</h1>
      {children}
      {busy && <p role="status">Working…</p>}
      {error && <p role="alert">{error}</p>}
    </dialog>
  );
}
export function EventForm({ event = {}, submit }) {
  const today = new Date();
  const localDay = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
  const days = event.day
    ? Math.round((Date.parse(event.expires) - Date.parse(event.day)) / 86400000)
    : 30;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(e.currentTarget));
        for (const key of ["uploads", "shared", "review"])
          data[key] = !!data[key];
        submit(data);
      }}
    >
      <label>
        Event name
        <input name="name" defaultValue={event.name} required maxLength={90} />
      </label>
      <label>
        Location
        <input name="location" defaultValue={event.location} />
      </label>
      <label>
        Description
        <input name="description" defaultValue={event.description} />
      </label>
      <label>
        Date
        <input
          name="day"
          type="date"
          defaultValue={event.day || localDay}
          required
        />
      </label>
      <label>
        Keep photos for (days)
        <input
          name="retention"
          type="number"
          min="1"
          max="365"
          defaultValue={days}
          required
        />
      </label>
      <label>
        Event status
        <select name="state" defaultValue={event.state || "Live"}>
          {["Live", "Upcoming", "Ended", "Archived"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </label>
      <label>
        Passcode
        <input
          name="passcode"
          type="password"
          minLength={4}
          placeholder={
            event.private
              ? "Leave blank to keep your passcode"
              : "Optional · at least 4 characters"
          }
        />
      </label>
      <label>
        <input
          name="uploads"
          type="checkbox"
          defaultChecked={event.uploads ?? true}
        />
        Allow uploads
      </label>
      <label>
        <input name="shared" type="checkbox" defaultChecked={event.shared} />
        Show all approved photos to members
      </label>
      <label>
        <input name="review" type="checkbox" defaultChecked={event.review} />
        Review member uploads before sharing
      </label>
      <button>{event.code ? "Save settings" : "Create event"}</button>
    </form>
  );
}
export function Share({ code }) {
  return ["find", "join"].map((kind) => {
    const link = location.origin + "/?" + kind + "=" + code;
    return (
      <div key={kind} className="share">
        <img
          width="138"
          alt={kind + " QR"}
          src={"/api/qr?link=" + encodeURIComponent(link)}
        />
        <div>
          <strong>
            {kind === "join" ? "Join & upload" : "Find my photos"}
          </strong>
          <p>{code}</p>
          <button
            className="outline"
            onClick={async (e) => {
              const btn = e.currentTarget;
              try {
                await navigator.clipboard.writeText(link);
                btn.textContent = "Copied";
              } catch {
                prompt("Copy link", link);
              }
            }}
          >
            Copy link
          </button>
        </div>
      </div>
    );
  });
}
