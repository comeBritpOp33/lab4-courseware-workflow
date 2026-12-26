// src/videoProps.js —— 与后端 courseware.py 保持一致的常量（帧率、各场景帧数）
export const FPS = 30;
export const TITLE_FRAMES = 120;
export const CONCEPT_FRAMES = 210;
export const QUIZ_FRAMES = 300;
export const PLAIN_FRAMES = 60;
export const OUTRO_FRAMES = 150;
export const WIDTH = 1280;
export const HEIGHT = 720;

export const THEMES = {
  starry: { bg: "#0b1026", card: "#1b2a4a", accent: "#8fb3ff", accent2: "#f5d67b" },
  aurora: { bg: "#06201f", card: "#0f3b3a", accent: "#66f0c8", accent2: "#ffe08a" },
  sunset: { bg: "#2a1020", card: "#5a1f2a", accent: "#ffb38a", accent2: "#ffeab0" },
  mono: { bg: "#141414", card: "#242424", accent: "#e6e6e6", accent2: "#9ad1ff" },
};
