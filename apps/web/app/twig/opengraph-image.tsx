import { ImageResponse } from "next/og";

export const alt = "Twig — website A/B testing from chat";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    <div style={{
      display: "flex", flexDirection: "column", justifyContent: "space-between",
      width: "100%", height: "100%", padding: "68px 76px", background: "#fafaf8", color: "#171717",
    }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 36 }}>
        <span>Twig</span>
        <span style={{ color: "#5638a5", fontSize: 26 }}>Powered by Flagsmith</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 88, lineHeight: 1.04, letterSpacing: -4 }}>
        <span>Website A/B testing</span>
        <span>from chat.</span>
      </div>
      <div style={{ display: "flex", color: "#525252", borderTop: "1px solid #deded9", paddingTop: 22, fontSize: 27 }}>
        Test a change. Find what works.
      </div>
    </div>,
    size,
  );
}
