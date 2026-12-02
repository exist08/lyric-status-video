import React from "react";
import { Composition } from "remotion";
import { LyricStatus, calcLyricMeta, type LyricProps } from "./LyricStatus";
import example from "./songs/example.json";

// One composition for every song: pick the song with --props=src/songs/<name>.json
export const RemotionRoot: React.FC = () => (
  <Composition
    id="LyricStatus"
    component={LyricStatus}
    calculateMetadata={calcLyricMeta}
    defaultProps={example as LyricProps}
    durationInFrames={300}
    fps={30}
    width={1080}
    height={1920}
  />
);
