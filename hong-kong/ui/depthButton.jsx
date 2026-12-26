import React from 'react'

export function DepthButton({ depth, en, onToggle, ready = true }) {
  const title = depth
    ? en
      ? 'Switch to 2D · Right-drag or use two fingers to tilt and rotate'
      : '切換到 2D · 按住右鍵拖曳或用雙指調整視角'
    : en
      ? 'Switch to 3D buildings and terrain'
      : '切換到 3D 建築與地形'
  return (
    <button
      type="button"
      disabled={!ready}
      data-test="depth-mode"
      data-view={depth ? '3D' : '2D'}
      className="icon-btn depth-mode"
      aria-label={title}
      title={title}
      onClick={onToggle}
    >
      {depth ? '2D' : '3D'}
    </button>
  )
}
