import React, { useState } from 'react'
import { createPortal } from 'react-dom'
import { Sheet } from './glasskit'

export function MapHelp({ en }) {
  const [open, setOpen] = useState(false)
  const L = (zh, english) => en ? english : zh
  return (
    <>
      <button
        type="button"
        className="plain map-guide-link"
        data-test="map-help"
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        {L('地圖操作', 'Map controls')}
      </button>
      {open && createPortal(
        <Sheet label={L('地圖操作', 'Map controls')} aria={L('關閉', 'Close')} close={() => setOpen(false)}>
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
