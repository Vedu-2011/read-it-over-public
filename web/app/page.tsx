import { Hero } from "@/components/home/Hero";
import { QuestionScene } from "@/components/home/QuestionScene";
import { TryYourOwn } from "@/components/home/TryYourOwn";
import { SITE_URL } from "@/lib/links";
import { pageMeta } from "@/lib/share";
import "./home.css";

export const metadata = pageMeta(SITE_URL, "/");

export default function Home() {
  return (
    <main id="main" className="home">
      <Hero />
      <QuestionScene />
      <TryYourOwn />
    </main>
  );
}
