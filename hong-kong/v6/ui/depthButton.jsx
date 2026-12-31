import React, { useState } from 'react'
import { createPortal } from 'react-dom'
import { CircleHelp } from 'lucide-react'
import { Sheet } from './glasskit'

export function DepthButton({ depth, en, onToggle, ready = true }) {
  const [help, setHelp] = useState(false)
  const L = (zh, english) => en ? english : zh
  const title = depth
    ? en
      ? 'Switch to 2D · Right-drag or use two fingers to tilt and rotate'
      : '切換到 2D · 按住右鍵拖曳或用雙指調整視角'
    : en
      ? 'Switch to 3D buildings and terrain'
      : '切換到 3D 建築與地形'
  return (
    <>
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
      <button
        type="button"
        className="icon-btn map-help"
        data-test="map-help"
        aria-label={L('地圖操作', 'Map controls')}
        title={L('地圖操作', 'Map controls')}
        aria-haspopup="dialog"
        aria-expanded={help}
        onClick={() => setHelp(true)}
      >
        <CircleHelp size={18} aria-hidden="true" />
      </button>
      {help && createPortal(
        <Sheet label={L('地圖操作', 'Map controls')} aria={L('關閉', 'Close')} close={() => setHelp(false)}>
          <p>{L('先熟悉視角，再選取管段。這些操作不會改變出題設定或檢查結果。', 'Explore the view before choosing a pipe. These controls do not change the challenge or inspection results.')}</p>
          <dl className="map-control-guide">
            <dt>{L('移動', 'Move')}</dt>
            <dd>{L('拖曳地圖空白處；觸控裝置可用單指拖曳。', 'Drag an empty part of the map, or drag with one finger on a touch screen.')}</dd>
            <dt>{L('縮放', 'Zoom')}</dt>
            <dd>{L('使用滑鼠滾輪、雙指開合，或地圖的加減按鈕。', 'Use the mouse wheel, pinch with two fingers, or use the map’s plus and minus buttons.')}</dd>
            <dt>{L('旋轉與傾斜', 'Rotate and tilt')}</dt>
            <dd>{L('在 3D 模式按住滑鼠右鍵拖曳，或用雙指旋轉及上下移動。', 'In 3D, drag with the right mouse button, or use two fingers to rotate and tilt.')}</dd>
            <dt>{L('精確選取', 'Select precisely')}</dt>
            <dd>{L('切換至 2D 可更清楚地選取管段；再切換回 3D 查看建築與地形。', 'Switch to 2D to select pipes more clearly, then return to 3D to explore buildings and terrain.')}</dd>
          </dl>
        </Sheet>, document.body,
      )}
    </>
  )
}
