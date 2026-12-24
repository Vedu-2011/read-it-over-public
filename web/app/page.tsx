import { Hero } from "@/components/home/Hero";
import { QuestionScene } from "@/components/home/QuestionScene";
import { CountBand } from "@/components/home/CountBand";
import { HowSteps } from "@/components/home/HowSteps";
import { Reel } from "@/components/home/Reel";
import { Closing } from "@/components/home/Closing";
import { PdfDrop } from "@/components/home/PdfDrop";
import "./home.css";

export default function Home() {
  return (
    <main id="main" className="home">
      <Hero />
      <QuestionScene />
      <CountBand />
      <HowSteps />
      <Reel />
      <Closing />
      <PdfDrop />
    </main>
  );
}
