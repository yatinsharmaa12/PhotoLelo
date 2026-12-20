import { ArrowRight, Camera, Download, QrCode, Ticket } from "lucide-react";
export function Home({ invite, scan }) {
  return (
    <>
      <section className="hero">
        <div className="intro">
          <h1>
            Your photos,
            <br />
            <em>found in a smile.</em>
          </h1>
          <p>
            Find the moments you’re in, from the first winter wedding dance to
            the last sparkler. Enter your event code and take a selfie.
          </p>
          <form
            className="code"
            onSubmit={(e) => {
              e.preventDefault();
              invite(e.target.elements.code.value);
            }}
          >
            <Ticket />
            <input
              required
              name="code"
              aria-label="Event code"
              placeholder="Enter event code"
            />
            <button>
              Find photos <ArrowRight />
            </button>
          </form>
          <button className="text scan" onClick={scan}>
            <QrCode />
            Scan QR code
          </button>
        </div>
        <div className="collage">
          <figure className="dance">
            <img src="/1587927.jpeg" alt="Concert lights" />
          </figure>
          <figure className="wedding">
            <img src="/3014856.jpeg" alt="Wedding under string lights" />
          </figure>
          <figure className="friends">
            <img src="/708440.jpeg" alt="Friends laughing together" />
            <span className="tape" />
          </figure>
          <svg
            className="rays"
            viewBox="0 0 70 60"
            stroke="currentColor"
            strokeWidth="5"
            strokeLinecap="round"
          >
            <path d="M5 38l24 9M26 10l15 25M58 4l-2 24" />
          </svg>
        </div>
      </section>
      <section id="how">
        <h2 className="heading">How it works</h2>
        <div className="steps">
          {[
            [QrCode, "Open your event", "Scan a QR or enter the code."],
            [Camera, "Take a selfie", "Match your face to event photos."],
            [Download, "Save your photos", "Download one or grab a ZIP."],
          ].map(([Icon, title, text]) => (
            <div key={title}>
              <span>
                <Icon />
              </span>
              <div>
                <strong>{title}</strong>
                <p>{text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
