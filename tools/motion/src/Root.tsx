import React from "react";
import {Composition, AbsoluteFill, interpolate, useCurrentFrame, spring, useVideoConfig} from "remotion";

// Plantilla de prueba: titular con entrada por resorte sobre fondo transparente (alfa).
const Title: React.FC<{text: string}> = ({text}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame, fps, config: {damping: 14}});
  const opacity = interpolate(frame, [0, 6], [0, 1], {extrapolateRight: "clamp"});
  return (
    <AbsoluteFill style={{background: "transparent", justifyContent: "center", alignItems: "center"}}>
      <div style={{
        fontFamily: "Inter, Arial, sans-serif", fontWeight: 900, fontSize: 120, color: "#B2DD4C",
        transform: `scale(${0.6 + 0.4 * s})`, opacity, textAlign: "center", lineHeight: 1.05,
        textShadow: "0 6px 24px rgba(0,0,0,0.35)", maxWidth: 800,
      }}>{text}</div>
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => (
  <Composition id="Title" component={Title} durationInFrames={90} fps={30} width={1080} height={1920}
    defaultProps={{text: "Handoffs cost you"}} />
);
