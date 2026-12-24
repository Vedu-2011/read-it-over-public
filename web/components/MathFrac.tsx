// A real MathML fraction: screen readers read it as a fraction ("2 over 1"), and it draws as a stacked fraction.
export function MathFrac({ n, d, className }: { n: number | string; d: number | string; className?: string }) {
  return (
    <math className={className}>
      <mfrac>
        <mn>{n}</mn>
        <mn>{d}</mn>
      </mfrac>
    </math>
  );
}
