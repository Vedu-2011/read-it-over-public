import { Hero } from "@/components/home/Hero";
import { QuestionScene } from "@/components/home/QuestionScene";
import { TryYourOwn } from "@/components/home/TryYourOwn";
import "./home.css";

export default function Home() {
  return (
    <main id="main" className="home">
      <Hero />
      <QuestionScene />
      <TryYourOwn />
    </main>
  );
}
