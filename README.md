# Elaichi — 360° walk-through

The café rendered in Blender (`../elaichi-blender`), shown as four 360° panoramas you can look around in
and walk between. The older photo-based site in `../elaichi-cafe-site` is the backup.

- Open `index.html` through a local server (`npx serve .` or VS Code Live Server), not by double-clicking:
  browsers block the panorama images on `file://` pages.
- `js/data.js` holds the menu, dishes, reviews and panels (same file as the backup site).
- `js/tour.js` is generated: `python3 _source/tools/make_tour.py _source/hotspots.json js/tour.js`.
  It says where each clickable spot and each "walk here" ring sits in each panorama.
- `assets/pano/` holds the panoramas (4096 × 2048 JPEG, plus 1024 × 512 previews that load first).
  New renders from Blender: save as JPEG quality 86 with the same names.
- `?flat` at the end of the URL shows the fallback for browsers without WebGL.
- The food models are CC BY 4.0, so the Credits link must stay on the page.
- Before using this for a real client, remove the `noindex` line in `index.html` and the fine print.

## Sitting down and ordering

- **Order** in the top bar opens the order pad: the whole menu with + and −, the bill, a name and a note.
  Drinks can also be added from their slip (menu board → drink → *Add to order*), and food from the plate view.
- From **At the tables**, each table top has a brass ring. Click it to sit down; the order pad opens.
  The kitchen needs a table, so *Send to the kitchen* only appears once you are seated
  (the pad offers *Find a table* and the table numbers 1–7 otherwise).
- Orders go to `api/order.js`, a Vercel function that emails them through Resend. It checks every price
  against `api/menu.json`, never against what the browser sends. Set these in the Vercel project
  (Settings → Environment Variables), then redeploy:
  - `RESEND_API_KEY` — a key from resend.com
  - `ORDER_EMAIL` — where orders go (the Resend account's own email while no domain is verified)
  - `ORDER_FROM` — optional, e.g. `Elaichi Orders <orders@yourdomain.com>` once a domain is verified in Resend
- Changed a name or price in `js/data.js`? Run `node _source/tools/make_menu.js` so the server's menu matches.

### The view from each seat

`js/seats.js` is generated: `python3 _source/tools/make_seats.py _source/hotspots.json js/seats.js`.
It places the rings and, for each table, the panorama seen from its seat (`assets/pano/seat-t1.jpg` …
`seat-t7.jpg`, plus `-small.jpg` previews at 1024 × 512). A table without its panorama still works:
the view leans in toward it instead. To render them on the Mac (about 7 minutes a seat on the GPU):

    cd ../elaichi-blender
    /Applications/Blender.app/Contents/MacOS/Blender -b elaichi_cafe_v10.blend1 \
        --python ../elaichi-cafe-360/_source/tools/render_seats.py

Then make the small previews and regenerate `js/seats.js` (it switches each rendered seat on):

    cd ../elaichi-cafe-360
    for f in assets/pano/seat-t?.jpg; do sips -z 512 1024 "$f" --out "${f%.jpg}-small.jpg"; done
    python3 _source/tools/make_seats.py _source/hotspots.json js/seats.js
