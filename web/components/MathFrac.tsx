// A real MathML fraction: screen readers read it as a fraction ("2 over 1"), and it draws as a stacked fraction.
export function MathFrac({ n, d, className }: { n: number | string; d: number | string; className?: string }) {
  return (
    <math className={className}>
      <mfrac linethickness="2px">
        <mn>{n}</mn>
        <mn>{d}</mn>
      </mfrac>
    </math>
  );
}
