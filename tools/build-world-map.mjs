// Draws app/static/world.svg, the background of the map. Run by hand once: the web only uses the result.
// Shapes: Natural Earth 1:50m (public domain), from the npm package "world-atlas".
//
// In an empty folder:
//   npm install world-atlas@2 topojson-client@3 topojson-simplify@3 d3-geo@3
//   cp <repo>/tools/build-world-map.mjs . && node build-world-map.mjs <repo>/app/static/world.svg
import { readFileSync, writeFileSync } from "node:fs";
import { geoMercator, geoPath } from "d3-geo";
import { merge, mesh } from "topojson-client";
import { presimplify, quantile, simplify } from "topojson-simplify";

const atlas = JSON.parse(readFileSync("node_modules/world-atlas/countries-50m.json"));
const weighted = presimplify(atlas);
const world = simplify(weighted, quantile(weighted, 0.4)); // keep only the 40 % of points that matter most

const countries = world.objects.countries;
countries.geometries = countries.geometries.filter((c) => c.properties.name !== "Antarctica");

// Mercator where 1 unit is 1 degree of longitude. mapY() in app/static/map.js does the same for the cities.
const path = geoPath(geoMercator().scale(180 / Math.PI).translate([0, 0]).precision(0)).digits(2);

writeFileSync(process.argv[2], `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-180 -110 360 180">
<path id="land" d="${path(merge(world, countries.geometries))}"/>
<path id="borders" fill="none" d="${path(mesh(world, countries, (a, b) => a !== b))}"/>
</svg>
`);
