import L from "leaflet";
import { useEffect, useMemo, useRef } from "react";
import { GeoJSON, MapContainer } from "react-leaflet";
import { useTranslation } from "react-i18next";
import type { DistrictShapes } from "./api";

const BASE: L.PathOptions = { color: "#ffffff", weight: 1.5, fillColor: "#b9cdb8", fillOpacity: 1 };
const ON: L.PathOptions = { ...BASE, fillColor: "#315c45" };

type Props = { shapes: DistrictShapes; value: string; onPick: (district: string) => void };

/** Boundaries only, no map tiles: it works offline and shows nothing the product does not cover. */
export default function DistrictMap(props: Props) {
  const bounds = useMemo(() => L.geoJSON(props.shapes).getBounds(), [props.shapes]);
  return (
    // The list beside the map does the same job for keyboard and screen-reader users.
    <div className="leaflet-wrap" aria-hidden="true">
      <MapContainer
        bounds={bounds}
        zoomSnap={0.1}
        zoomControl={false}
        scrollWheelZoom={false}
        doubleClickZoom={false}
        dragging={false}
        touchZoom={false}
        boxZoom={false}
        keyboard={false}
        attributionControl={false}
      >
        <Shapes {...props} />
      </MapContainer>
    </div>
  );
}

/** Separate because MapContainer mounts its children late; effects here run once the layer exists. */
function Shapes({ shapes, value, onPick }: Props) {
  const { t, i18n } = useTranslation();
  const layer = useRef<L.GeoJSON>(null);
  const pick = useRef(onPick);
  pick.current = onPick;

  useEffect(() => {
    layer.current?.eachLayer((l) => {
      const path = l as L.Path & { feature: GeoJSON.Feature };
      const name = path.feature.properties!.district as string;
      path.setStyle(name === value ? ON : BASE);
      path.unbindTooltip();
      path.bindTooltip(t(`districts.${name}`), { sticky: true });
    });
  }, [shapes, value, i18n.resolvedLanguage]);

  return (
    <GeoJSON
      ref={layer}
      data={shapes}
      style={BASE}
      onEachFeature={(f, l) => l.on("click", () => pick.current(f.properties.district))}
    />
  );
}
