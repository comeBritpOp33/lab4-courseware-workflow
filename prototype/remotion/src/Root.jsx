import React from "react";
import { Composition } from "remotion";
import { LearningVideo } from "./LearningVideo.jsx";
import { FPS, WIDTH, HEIGHT } from "./videoProps.js";

export const RemotionRoot = () => {
  return (
    <Composition
      id="LearningVideo"
      component={LearningVideo}
      durationInFrames={2310}
      fps={FPS}
      width={WIDTH}
      height={HEIGHT}
      defaultProps={{
        title: "数据结构 · 栈与队列",
        style: "standard",
        theme: "starry",
        frames: 2310,
        nodes: [],
        quizzes: [],
      }}
      calculateMetadata={({ props }) => ({
        durationInFrames: props.frames || 2310,
        fps: FPS,
        width: WIDTH,
        height: HEIGHT,
      })}
    />
  );
};
