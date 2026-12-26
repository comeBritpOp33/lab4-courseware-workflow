// src/scenes.jsx —— 四类场景：片头 / 讲解 / 测验 / 片尾
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { THEMES } from "./videoProps.js";

const font = '"Microsoft YaHei", "PingFang SC", sans-serif';

function Fade({ children, delay = 0, dur = 18 }) {
  const frame = useCurrentFrame();
  const o = interpolate(frame - delay, [0, dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const y = interpolate(frame - delay, [0, dur], [24, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return <div style={{ opacity: o, transform: `translateY(${y}px)`, width: "100%" }}>{children}</div>;
}

function Shell({ theme, children }) {
  const t = THEMES[theme] || THEMES.starry;
  return (
    <AbsoluteFill style={{
      background: `radial-gradient(1200px 600px at 20% 0%, ${t.card}, ${t.bg} 70%)`,
      color: "#f2f5ff", fontFamily: font, padding: "56px 72px", boxSizing: "border-box",
    }}>
      {children}
    </AbsoluteFill>
  );
}

export const TitleScene = ({ title, nodes, look }) => {
  const t = THEMES[look.theme] || THEMES.starry;
  return (
    <Shell theme={look.theme}>
      <Fade>
        <div style={{ fontSize: 26, letterSpacing: 6, color: t.accent }}>启思 · 课件工作流</div>
        <div style={{ fontSize: 76, fontWeight: 800, marginTop: 18, lineHeight: 1.15 }}>{title}：从要点到会做题</div>
        <div style={{ fontSize: 26, marginTop: 26, color: t.accent2 }}>
          本期 {nodes.length} 个知识点 · 先讲后测 · 每段讲解 7 秒
        </div>
      </Fade>
    </Shell>
  );
};

export const ConceptScene = ({ node, look }) => {
  const t = THEMES[look.theme] || THEMES.starry;
  return (
    <Shell theme={look.theme}>
      <Fade>
        <div style={{
          display: "inline-block", padding: "6px 16px", borderRadius: 999,
          background: t.accent, color: t.bg, fontWeight: 700, fontSize: 22,
        }}>讲解 · {node.name}</div>
      </Fade>
      <Fade delay={10}>
        <div style={{ fontSize: 50, fontWeight: 700, marginTop: 30, lineHeight: 1.35 }}>
          {node.summary}
        </div>
      </Fade>
      <Fade delay={24}>
        <div style={{
          marginTop: 34, padding: "18px 24px", borderRadius: 16,
          background: "rgba(255,255,255,0.08)", border: "1px solid rgba(255,255,255,0.16)",
          fontSize: 26, lineHeight: 1.5,
        }}>
          <span style={{ color: t.accent2, fontWeight: 700 }}>易错点　</span>
          {node.misconception || ""}
        </div>
      </Fade>
      <Fade delay={36}>
        <div style={{ marginTop: 22, fontSize: 22, opacity: 0.82 }}>
          学习目标：{node.objective}
        </div>
      </Fade>
    </Shell>
  );
};

export const QuizScene = ({ quiz, look }) => {
  const t = THEMES[look.theme] || THEMES.starry;
  const frame = useCurrentFrame();
  const reveal = frame > 150;   // 后 5 秒揭示答案
  return (
    <Shell theme={look.theme}>
      <Fade>
        <div style={{
          display: "inline-block", padding: "6px 16px", borderRadius: 999,
          background: t.accent2, color: "#1a1220", fontWeight: 700, fontSize: 22,
        }}>当堂检测 · {quiz.name}</div>
      </Fade>
      <Fade delay={8}>
        <div style={{ fontSize: 40, fontWeight: 700, marginTop: 26, lineHeight: 1.4 }}>
          {quiz.stem}
        </div>
      </Fade>
      <div style={{ marginTop: 24, display: "grid", gap: 12 }}>
        {quiz.options.map((op, i) => {
          const isAns = reveal && i === quiz.answer;
          return (
            <Fade key={i} delay={16 + i * 4}>
              <div style={{
                fontSize: 28, padding: "12px 20px", borderRadius: 12,
                background: isAns ? "rgba(102,240,200,0.22)" : "rgba(255,255,255,0.07)",
                border: isAns ? `2px solid ${t.accent}` : "1px solid rgba(255,255,255,0.14)",
                fontWeight: isAns ? 800 : 500,
              }}>
                {String.fromCharCode(65 + i)}. {op}
              </div>
            </Fade>
          );
        })}
      </div>
      {reveal && (
        <Fade delay={0} dur={12}>
          <div style={{ marginTop: 18, fontSize: 24, color: t.accent2 }}>
            答案 {String.fromCharCode(65 + quiz.answer)}　{quiz.explain}
          </div>
        </Fade>
      )}
    </Shell>
  );
};

export const OutroScene = ({ nodes, look }) => {
  const t = THEMES[look.theme] || THEMES.starry;
  return (
    <Shell theme={look.theme}>
      <Fade>
        <div style={{ fontSize: 52, fontWeight: 800 }}>本期小结</div>
      </Fade>
      <Fade delay={10}>
        <div style={{ marginTop: 28, fontSize: 30, lineHeight: 1.9 }}>
          {nodes.map((n, i) => (
            <div key={n.id}>✓ {n.name}</div>
          ))}
        </div>
      </Fade>
      <Fade delay={26}>
        <div style={{ marginTop: 34, fontSize: 24, color: t.accent2 }}>
          学习目标：{nodes.map((n) => n.objective).join("；")}
        </div>
      </Fade>
    </Shell>
  );
};
