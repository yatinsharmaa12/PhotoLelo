# PhotoLelo · Winter wedding photo finder

Guests at a winter wedding can find their own photos without asking a photographer to send the whole album. The organizer creates a private event, shares a guest code, and uploads photos. Guests consent to a camera check and receive matching approved photos.

## Run on the Mac

Python 3.12, pip and an AWS CLI profile with access to S3 and Rekognition are needed. From this directory run `bash run.sh`. The launcher installs dependencies on the first run and checks AWS access. Open http://localhost:8000 after startup. Stop with Ctrl+C. Use one server process. No CloudShell, CloudFormation, Docker or public database required.

The launcher defaults to AWS profile yatin, Sydney, and the existing private deployment bucket. It checks the account ID and bucket ownership. For another account, set AWS_PROFILE, PHOTOLELO_ACCOUNT and BUCKET in your shell. The bucket must be private, in Sydney and owned by the selected account. Use a dedicated private bucket for a real deployment. Only the media/ prefix is used for photos. The original deployment files remain separate. No S3 CORS changes required.

## Demo in two browser windows

1. Create an organizer account. Choose Create event, a current date, Live status and a passcode. Leave shared gallery off. Use a short retention period.
2. Upload a small JPEG or PNG with a clear face. Use only consenting participants. Wait for processing to finish. Failed uploads can be selected again.
3. Choose Share and copy the guest link or event code. Open a separate Incognito window on the same Mac. Use the guest flow, enter the passcode, and allow camera access. Localhost QR links only work on the host machine. A separate phone needs a reachable HTTPS origin.
4. Look straight at the camera, capture, then tilt sideways about 20 degrees and capture again. Check My matches and download one photo or a ZIP. Try a different guest to demonstrate isolation.
5. For the hackathon recording, show your app together with the S3 media folder and the event collection's face count. Keep tokens, signed links, email addresses and private photos out of the recording.

Optional live test from this directory with two different consented pictures of the same person:
```sh
bash run.sh check "/path/to/group.jpg" "/path/to/selfie.jpg"
```
This creates a temporary collection, indexes the group, verifies S3 retrieval and searches with a single-face selfie. It tries to delete both objects and the collection in a finally block. If interrupted or deletion fails, check the printed prefix and collection. This test does not exercise the two-camera-frame check.

Offline API integration test after installation:
```sh
.venv/bin/python -m pip install 'httpx>=0.28,<1'
.venv/bin/python -m unittest discover -v
```
Uses synthetic images, a temporary SQLite database and AWS SDK stubs. No real face recognition is performed in this test.

## Editing the app

| Location | Responsibility |
| --- | --- |
| frontend/src/main.jsx | App state, navigation and session flow |
| frontend/src/components | Home, forms, camera, sharing and gallery |
| frontend/src/api.js | Requests, upload checksums, invitations and downloads |
| backend/main.py | FastAPI entry point and router registration |
| backend/api | Auth, events, uploads, matches, photos, WebSocket and QR endpoints |
| backend/services | AWS clients, S3 objects, image processing and Rekognition |
| backend/database.py and schema.sql | SQLite connection, transactions and tables |
| backend/sessions.py and security.py | Session validation, passwords and visibility rules |
| backend/worker.py | Background processing, retries and expiry cleanup |
| scripts | AWS preflight and optional live smoke test |
| tests and frontend/tests | Backend integration and simulated browser checks |
| out | Generated browser files served by FastAPI |

Edit the React sources under frontend/src. The browser bundle is included. Node is only needed to rebuild it or run the browser tests. Use Node 20 or newer.

```sh
cd frontend
npm install
npm run build
npm test
```

Restart the app after backend changes. Reload the browser after frontend builds. The API explorer is at http://localhost:8000/docs. The frontend is a React web app, not a native mobile package.

## Implementation and limits

FastAPI serves an editable React app rebuilt from the supplied design. The original Next.js source was absent from the archive. SQLite stores permissions, login sessions and a durable job queue. A worker checks JPEG/PNG images, makes previews and uses backend/services for private S3 objects, IndexFaces and per-event collections named photolelo-demo-EVENTCODE. The standalone photolelo-faces collection stays untouched. Search uses two DetectFaces requests, CompareFaces and SearchFacesByImage. A similarity score is not proof of identity. The tilt check does not guarantee liveness. This is a local demonstration, not a production security boundary.

AWS API and storage charges may apply. Originals can contain EXIF metadata. The app sends selfies to Rekognition and does not write selfie frames to disk. Face vectors stay in AWS until deleted. Thumbnails use five-minute signed URLs. Local sessions, password hashes, metadata and pending uploads persist in .data/. Expiry cleanup runs only while the server runs. Remove test photos via the organizer controls and let expiry cleanup run before discarding the database. Do not commit .data, credentials, deployment archives or private photos.

Credits: supplied PhotoLelo frontend and backend, FastAPI, Python SQLite, Pillow, boto3, python-qrcode and Uvicorn. React, Lucide, esbuild and the jsQR decoder from the supplied export. Local adaptation and tests assisted by OpenAI Codex. Verify rights to the supplied images and include the applicable asset and dependency licenses before publishing.
