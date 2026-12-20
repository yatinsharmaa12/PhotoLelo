import { useEffect, useRef, useState } from "react";
import { Camera, Download, Star, Upload, Share2 } from "lucide-react";
import { api, upload, download } from "../api";
function Photo({ photo, album, base, run, act }) {
  const [src, setSrc] = useState("");
  const active = !["processing", "failed"].includes(photo.status);
  const url = base + "/photo/" + photo.id;
  useEffect(() => {
    if (!active) return;
    let disposed = false;
    const load = () =>
      api(url)
        .then((data) => {
          if (!disposed) setSrc(data.url);
        })
        .catch(() => {
          if (!disposed) setSrc("failed");
        });
    load();
    return () => {
      disposed = true;
    };
  }, [url, active]);
  return (
    <article>
      {active && src && src !== "failed" ? (
        <img
          alt="Event photograph"
          src={src}
          onError={() => setSrc("failed")}
        />
      ) : (
        <p>
          {!active
            ? photo.status
            : src === "failed"
              ? "Preview unavailable"
              : "Loading…"}
        </p>
      )}
      <div className="row">
        {active && photo.status !== "approved" && <small>{photo.status}</small>}
        {active && album.member && (
          <button
            className="text"
            aria-label="Favorite"
            aria-pressed={photo.star}
            onClick={() => act(photo.id, photo.star ? "unstar" : "star")}
          >
            <Star fill={photo.star ? "currentColor" : "none"} />
          </button>
        )}
        {active && album.state !== "Upcoming" && (
          <button
            className="text"
            aria-label="Download photo"
            onClick={() =>
              run(() => download(url + "?original=true", photo.id))
            }
          >
            <Download />
          </button>
        )}
        {active && album.admin && photo.status !== "approved" && (
          <button className="text" onClick={() => act(photo.id, "approve")}>
            Approve
          </button>
        )}
        {album.admin || photo.mine ? (
          <button
            className="text"
            onClick={() =>
              confirm("Delete this photo?") && act(photo.id, "remove")
            }
          >
            Delete
          </button>
        ) : (
          <button className="text" onClick={() => act(photo.id, "report")}>
            Report
          </button>
        )}
      </div>
    </article>
  );
}
export function Gallery({
  album,
  show,
  run,
  busy,
  home,
  tab,
  setTab,
  refresh,
}) {
  const base = "events/" + album.code;
  const file = useRef(null);
  const [message, setMessage] = useState("");
  useEffect(() => {
    let closed = false,
      socket,
      timer;
    function connect() {
      socket = new WebSocket(
        location.origin.replace(/^http/, "ws") + "/api/live/" + album.code,
      );
      socket.onopen = () => socket.send(localStorage.session);
      socket.onmessage = (e) => {
        if (!closed && e.data === "refresh") refresh().catch(() => {});
      };
      socket.onclose = (e) => {
        if (!closed && e.code !== 1008) timer = setTimeout(connect, 3000);
      };
    }
    connect();
    return () => {
      closed = true;
      clearTimeout(timer);
      socket.close();
    };
  }, [album.code, refresh]);
  useEffect(() => {
    if (!album.photos.some((p) => p.status === "processing")) return;
    const timer = setInterval(() => refresh().catch(() => {}), 4000);
    return () => clearInterval(timer);
  }, [album, refresh]);
  function act(id, action) {
    run(async () => {
      await api(base + "/photo/" + id + "?action=" + action, {});
      await refresh();
    });
  }
  function member(action, uid = 0) {
    run(async () => {
      await api(base + "/membership?action=" + action + "&uid=" + uid, {});
      if (action === "leave") await home();
      else await refresh();
    });
  }
  async function add(files) {
    let duplicates = 0;
    try {
      for (const [index, photo] of files.entries()) {
        setMessage("Uploading " + (index + 1) + " of " + files.length);
        if (await upload(base, photo)) duplicates++;
      }
      setTab("All");
      setMessage(
        files.length -
          duplicates +
          " queued · " +
          duplicates +
          " duplicates skipped",
      );
    } catch (error) {
      setMessage("Upload interrupted");
      throw error;
    } finally {
      await refresh();
    }
  }
  const visible = album.photos.filter((p) =>
    tab === "My matches"
      ? p.matched
      : tab === "Favorites"
        ? p.star
        : tab === "Review"
          ? ["pending", "reported"].includes(p.status)
          : true,
  );
  const ids = visible
    .filter((p) => !["processing", "failed"].includes(p.status))
    .map((p) => p.id);
  return (
    <section className="dash">
      <button className="text" onClick={() => run(home)}>
        ← Home
      </button>
      <h1>{album.name}</h1>
      <p>
        {[album.location, album.day, album.state, "Code " + album.code]
          .filter(Boolean)
          .join(" · ")}
      </p>
      {album.description && <p>{album.description}</p>}
      <div className="row">
        {album.canUpload && (
          <>
            <input
              hidden
              multiple
              type="file"
              accept="image/jpeg,image/png"
              ref={file}
              onChange={(e) => {
                const files = Array.from(e.target.files);
                e.target.value = "";
                if (
                  files.length &&
                  confirm(
                    "I have consent to upload these photos and index faces for this event.",
                  )
                )
                  run(() => add(files));
              }}
            />
            <button disabled={busy} onClick={() => file.current.click()}>
              <Upload />
              Upload photos
            </button>
          </>
        )}
        {album.state !== "Upcoming" && (
          <button onClick={() => show("Take a selfie")}>
            <Camera />
            Find my photos
          </button>
        )}
        {album.member && (
          <button className="outline" onClick={() => show("Share event")}>
            <Share2 />
            Share
          </button>
        )}
        {album.admin && (
          <button className="outline" onClick={() => show("Event settings")}>
            Event settings
          </button>
        )}
      </div>
      <p role="status">{message}</p>
      {album.admin && album.members.length > 0 && (
        <details>
          <summary>Manage members</summary>
          {album.members.map((m) => (
            <div className="row" key={m.uid}>
              {m.name}
              <button
                className="text"
                onClick={() => member(m.blocked ? "restore" : "remove", m.uid)}
              >
                {m.blocked ? "Restore" : "Remove"}
              </button>
            </div>
          ))}
        </details>
      )}
      <div className="row tabs">
        {(album.member
          ? [
              "All",
              "My matches",
              "Favorites",
              ...(album.admin ? ["Review"] : []),
            ]
          : ["My matches"]
        ).map((label) => (
          <button
            key={label}
            className="text"
            aria-pressed={label === tab}
            onClick={() => setTab(label)}
          >
            {label}
          </button>
        ))}
        {ids.length > 0 && album.state !== "Upcoming" && (
          <button
            className="text"
            onClick={() => run(() => download(base + "/zip", album.code, ids))}
          >
            <Download />
            Save ZIP
          </button>
        )}
      </div>
      {visible.length === 0 && (
        <p>
          {tab === "My matches"
            ? "No matches yet. Try a selfie after photos have been processed."
            : "No photos here yet."}
        </p>
      )}
      <div className="grid">
        {visible.map((p) => (
          <Photo
            key={p.id}
            photo={p}
            album={album}
            base={base}
            run={run}
            act={act}
          />
        ))}
      </div>
      <p>Photos expire {album.expires}.</p>
      {album.member && !album.admin && (
        <button className="text" onClick={() => member("leave")}>
          Leave event
        </button>
      )}
    </section>
  );
}
