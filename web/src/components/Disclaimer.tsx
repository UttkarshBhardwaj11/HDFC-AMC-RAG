export function Disclaimer({ className = '' }: { className?: string }) {
  return (
    <p className={`text-xs text-[color:var(--text-muted)] ${className}`}>
      Facts-only. No investment advice.
    </p>
  )
}
