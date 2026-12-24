// React's JSX types don't list MathML elements yet; these are real HTML elements the browser renders (MathML Core).
import "react";

type MathProps = React.HTMLAttributes<HTMLElement> & { display?: "block" | "inline"; linethickness?: string };

declare module "react" {
  namespace JSX {
    interface IntrinsicElements {
      math: MathProps;
      mfrac: MathProps;
      mn: MathProps;
      mi: MathProps;
      mo: MathProps;
      mrow: MathProps;
    }
  }
}
