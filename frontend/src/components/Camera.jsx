import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import decode from "../vendor/jsqr";
export function Camera({ scan, code, done, run, busy }) {
  const video = useRef(null);
  const [first, setFirst] = useState(null),
    [error, setError] = useState(""),
    [ready, setReady] = useState(false);
  useEffect(() => {
    let stopped = false,
      stream;
    async function start() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: scan ? "environment" : "user" },
        });
        if (stopped) stream.getTracks().forEach((track) => track.stop());
        else video.current.srcObject = stream;
      } catch {
        setError(
          "Allow camera access on localhost or HTTPS, then reopen this dialog.",
        );
      }
    }
    start();
    return () => {
      stopped = true;
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [scan]);
  async function capture() {
    const frame = document.createElement("canvas"),
      source = video.current;
    const scale = Math.min(
      1,
      1280 / Math.max(source.videoWidth, source.videoHeight),
    );
    frame.width = source.videoWidth * scale;
    frame.height = source.videoHeight * scale;
    const ctx = frame.getContext("2d");
    ctx.drawImage(source, 0, 0, frame.width, frame.height);
    if (scan) {
      const result = decode(
        ctx.getImageData(0, 0, frame.width, frame.height).data,
        frame.width,
        frame.height,
      );
      if (!result)
        throw Error("No QR found. Move closer or enter the code manually.");
      return done(result.data);
    }
    const blob = await new Promise((resolve) =>
      frame.toBlob(resolve, "image/jpeg", 0.92),
    );
    if (!blob) throw Error("Could not capture the image.");
    if (!first) {
      setFirst(blob);
      return;
    }
    try {
      await api(
        "events/" + code + "/match?consent=true&split=" + first.size,
        new Blob([first, blob]),
      );
      await done();
    } finally {
      setFirst(null);
    }
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        run(capture);
      }}
    >
      <video
        autoPlay
        playsInline
        muted
        ref={video}
        className={scan ? "" : "mirror"}
        onLoadedData={() => setReady(true)}
      />
      {error ? (
        <p role="alert">{error}</p>
      ) : (
        <>
          <strong>
            {scan
              ? "Center the event QR code"
              : first
                ? "2 / 2 · Tilt your head sideways"
                : "1 / 2 · Look straight at the camera"}
          </strong>
          {!scan && (
            <label>
              <input type="checkbox" required />I agree to send two selfies to
              Amazon Rekognition to find my photos in this event. PhotoLelo does
              not save the selfies.
            </label>
          )}
          <button disabled={busy || !ready}>
            {scan
              ? "Read QR code"
              : first
                ? "Find my photos"
                : "Capture selfie"}
          </button>
        </>
      )}
    </form>
  );
}
