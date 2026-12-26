// src/LearningVideo.jsx —— 按 props 的 nodes/quizzes/style 拼时间线
import React from "react";
import { AbsoluteFill, Sequence } from "remotion";
import { TitleScene, ConceptScene, QuizScene, OutroScene } from "./scenes.jsx";
import {
  TITLE_FRAMES, CONCEPT_FRAMES, QUIZ_FRAMES, PLAIN_FRAMES, OUTRO_FRAMES,
} from "./videoProps.js";

function buildTimeline(props) {
  const style = props.style || "standard";
  const quizById = Object.fromEntries((props.quizzes || []).map((q) => [q.id, q]));
  const out = [{ type: "title", from: 0, dur: TITLE_FRAMES }];
  let cur = TITLE_FRAMES;
  (props.nodes || []).forEach((n) => {
    if (style !== "quiz") {
      out.push({ type: "concept", node: n, from: cur, dur: CONCEPT_FRAMES });
      cur += CONCEPT_FRAMES;
    }
    if (style === "standard" || style === "quiz") {
      const q = quizById[n.id];
      if (q) {
        out.push({ type: "quiz", quiz: q, from: cur, dur: QUIZ_FRAMES });
        cur += QUIZ_FRAMES;
      } else if (style === "standard") {
        out.push({ type: "plain", node: n, from: cur, dur: PLAIN_FRAMES });
        cur += PLAIN_FRAMES;
      }
    }
  });
  out.push({ type: "outro", from: cur, dur: OUTRO_FRAMES });
  return out;
}

export const LearningVideo = (props) => {
  const timeline = buildTimeline(props);
  const look = { theme: props.theme || "starry" };
  return (
    <AbsoluteFill style={{ backgroundColor: "#0b1026" }}>
      {timeline.map((s, i) => {
        if (s.type === "title") {
          return (
            <Sequence key={i} from={s.from} durationInFrames={s.dur}>
              <TitleScene title={props.title} nodes={props.nodes || []} look={look} />
            </Sequence>
          );
        }
        if (s.type === "concept") {
          return (
            <Sequence key={i} from={s.from} durationInFrames={s.dur}>
              <ConceptScene node={s.node} look={look} />
            </Sequence>
          );
        }
        if (s.type === "quiz") {
          return (
            <Sequence key={i} from={s.from} durationInFrames={s.dur}>
              <QuizScene quiz={s.quiz} look={look} />
            </Sequence>
          );
        }
        if (s.type === "plain") {
          return (
            <Sequence key={i} from={s.from} durationInFrames={s.dur}>
              <ConceptScene node={{ ...s.node, summary: "过渡" }} look={look} />
            </Sequence>
          );
        }
        return (
          <Sequence key={i} from={s.from} durationInFrames={s.dur}>
            <OutroScene nodes={props.nodes || []} look={look} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
