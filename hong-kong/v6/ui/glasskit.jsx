import React, { useEffect, useRef } from 'react'
import { GlassCard } from './glass/glass-card'
import { X, ChevronDown, LoaderCircle, Minus, Plus } from 'lucide-react'
export * from 'lucide-react'
const optics = {
  bendMode: 'bezel',
  bendDepth: 0.68,
  bendCurve: 10,
  dispersion: 0.05,
  borderAlpha: 0.5,
  borderColor: '#ffffff',
  outlineAlpha: 0.03,
  outlineColor: '#0e3761',
  light: 0.25,
  dark: { tintColor: '#11283d', tint: 0.55, borderAlpha: 0.22, borderColor: '#ffffff' },
}
export function Glass({ className = '', children, ...props }) {
  return (
    <GlassCard
      className={'frost ' + className}
      surface="liquid"
      tint={0.39}
      blur={6}
      optics={optics}
      {...props}
    >
      {children}
    </GlassCard>
  )
}
export function IconButton({ label, icon: Icon, size = 19, className = '', ...props }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      className={'icon-btn ' + className}
      {...props}
    >
      <Icon size={size} strokeWidth={2} />
    </button>
  )
}
export function Segment({ value, options, onChange, className = '', label }) {
  return (
    <div role="group" aria-label={label} className={'segment ' + className}>
      {options.map(([val, txt, Icon]) => (
        <button type="button" key={val} aria-pressed={value === val} onClick={() => onChange(val)}>
          {Icon && <Icon size={18} />}
          {txt}
        </button>
      ))}
    </div>
  )
}
// One compact editor in both modes. Enter the exact value or nudge one step.
// Keep invalid/partial edits local until blur. External updates never replace
// a number while the user is still typing its first digit.
export function Quantity({
  value,
  onChange,
  min = 1,
  max = 100,
  step = 1,
  unit = '%',
  label,
  caption = label,
  id,
}) {
  const [draft, edit] = React.useState(null)
  const clamp = (n) => Math.max(min, Math.min(max, min + Math.round((n - min) / step) * step))
  const apply = (n) => {
    const next = clamp(n)
    edit(null)
    if (next !== value) onChange(next)
  }
  const resolve = () => {
    if (draft == null) return
    if (draft === '' || !Number.isFinite(+draft)) {
      edit(null)
      return
    }
    apply(+draft)
  }
  const keys = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      e.currentTarget.blur()
      return
    }
    if (e.key === 'Escape' && draft != null) {
      e.preventDefault()
      e.stopPropagation()
      edit(null)
      return
    }
    const changed = {
      Home: min,
      End: max,
      ArrowLeft: value - step,
      ArrowDown: value - step,
      ArrowUp: value + step,
      ArrowRight: value + step,
      PageUp: value + 10 * step,
      PageDown: value - 10 * step,
    }
    if (e.key in changed && !e.altKey && !e.ctrlKey && !e.metaKey) {
      e.preventDefault()
      apply(changed[e.key])
    }
  }
  return (
    <div className="quantity">
      {caption && <span className="q-name">{caption}</span>}
      <div className="q-field" role="group" aria-label={label}>
        <button
          type="button"
          aria-label={label + ' −' + step}
          disabled={value <= min}
          onClick={() => apply(value - step)}
        >
          <Minus size={15} />
        </button>
        <div className="q-value">
          <input
            type="number"
            id={id}
            aria-label={label}
            inputMode="numeric"
            min={min}
            max={max}
            step={step}
            value={draft ?? value}
            onFocus={(e) => e.currentTarget.select()}
            onChange={(e) => {
              const s = e.currentTarget.value
              edit(s)
              if (s !== '' && Number.isInteger(+s) && +s === clamp(+s)) onChange(+s)
            }}
            onBlur={resolve}
            onKeyDown={keys}
          />
          {unit && <span>{unit}</span>}
        </div>
        <button
          type="button"
          aria-label={label + ' +' + step}
          disabled={value >= max}
          onClick={() => apply(value + step)}
        >
          <Plus size={15} />
        </button>
      </div>
    </div>
  )
}
export function SensorSetting({ en, value, count, onChange }) {
  const online = Math.round((count * value) / 100)
  const name = en ? 'Sensor availability' : '感測器可用率'
  return (
    <section className="sensors" data-test="sensors">
      <Quantity
        id="availability"
        value={value}
        min={0}
        max={100}
        label={name}
        onChange={onChange}
        caption={
          <>
            {name}
            <small>
              {value === 0
                ? en
                  ? 'No readings'
                  : '不會取得讀數'
                : online.toLocaleString('en-US') +
                  ' / ' +
                  count.toLocaleString('en-US') +
                  (en ? ' online' : ' 站')}
            </small>
          </>
        }
      />
    </section>
  )
}
export function TimeChoice({ id, className, label, times, value, onChange, now }) {
  return (
    <select
      id={id}
      className={'time-choice ' + (className || '')}
      value={value}
      aria-label={label}
      aria-valuetext={value + ' min'}
      onChange={(e) => onChange(Number(e.target.value))}
      onKeyDown={(e) => {
        const q = times.indexOf(value)
        const opt = {
          ArrowLeft: q - 1,
          ArrowRight: q + 1,
          ArrowUp: q - 1,
          ArrowDown: q + 1,
          Home: 0,
          End: times.length - 1,
        }
        if (e.key in opt && !e.altKey) {
          e.preventDefault()
          onChange(times[Math.max(0, Math.min(times.length - 1, opt[e.key]))])
        }
      }}
    >
      {times.map((n) => (
        <option value={n} key={n}>
          {n ? '+' + n + ' min' : now}
        </option>
      ))}
    </select>
  )
}
export function Action({ busy, icon: Icon, label, alt = false, ...props }) {
  return (
    <button
      type="button"
      className={'action' + (alt ? ' secondary' : '')}
      disabled={Boolean(busy)}
      {...props}
    >
      {busy ? <LoaderCircle className="spin" size={18} /> : Icon && <Icon size={18} strokeWidth={2.2} />}
      {label}
    </button>
  )
}
export function Sheet({ close, label, children, wide, aria }) {
  const ref = useRef()
  useEffect(() => {
    const prev = document.activeElement
    ref.current?.showModal()
    return () => {
      ref.current?.close()
      prev?.focus()
    }
  }, [])
  return (
    <dialog
      aria-label={label}
      ref={ref}
      className={wide ? 'wide' : ''}
      onCancel={(e) => {
        e.preventDefault()
        e.stopPropagation()
        close()
      }}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="sheet">
        <div className="row spread sheetHead">
          <h2>{label}</h2>
          <IconButton label={aria || 'Close'} icon={X} size={17} onClick={close} />
        </div>
        {children}
      </div>
    </dialog>
  )
}
