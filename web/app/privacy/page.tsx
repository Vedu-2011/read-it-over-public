import { Part } from "@/components/Part";
import { REPO_URL, SITE_URL } from "@/lib/links";
import { pageMeta } from "@/lib/share";
import "../how/how.css";

export const metadata = pageMeta(SITE_URL, "/privacy/", {
  title: "Privacy",
  description: "Your PDF, and every word you type, stays in your browser tab. No account, no cookies, no tracking. What the host of this site sees.",
});

// Every line here is a fact about the code. tests/e2e/privacy.spec.ts, tests/e2e/lock.spec.ts
// and extension/tests check the main ones in a real browser. The lines about Vercel come from its own notice.
export default function PrivacyPage() {
  return (
    <main id="main" className="how privacy">
      <header className="how-top wrap">
        <h1 className="h1 page">Privacy</h1>
        <p className="lead">Your PDF, and every word you type here, stays in your browser tab. I never get them.</p>
        <p>There is no account, and nothing asks for your name, email, age or where you are.</p>
      </header>

      <Part id="your-file" title="Your PDF">
        <p>
          When you choose or drop a PDF, your browser opens it in this tab. The program that reads the math comes down from this site and runs on your
          computer. The file is not uploaded. The words you type for a piece of math stay in the tab too.
        </p>
        <p>
          Each page also tells your browser to run only this site&rsquo;s own code and to load things from this site only.
        </p>
        <p>When you close or reload the tab, the page forgets the file and your words.</p>
      </Part>

      <Part id="saved" title="What stays on your computer">
        <ul className="lines">
          <li><b>The files you download.</b> The fixed PDF and the web copy go to your downloads folder. The fixed PDF is your file with words added, and small attached files that hold the math, or the words you chose for it, for programs that read them. It keeps nearly everything else that was in it, like an author&rsquo;s name, links and attached files. If your PDF already had scripts, or a button that runs something, they are still in the fixed copy, even a script set to run when the file opens. I don&rsquo;t check for those, so only share a file you trust. The web copy holds the words of the pages, with the name of your PDF as its title. If the PDF has words hidden in it, the web copy can show them.</li>
          <li><b>Copies of this site&rsquo;s own files.</b> Your browser may keep them so the next visit is faster, as it does for any site. Your PDF is not one of them.</li>
        </ul>
        <p>The site sets no cookies and saves nothing else in your browser. Your browser keeps its own list of downloads, with the names of the files.</p>
      </Part>

      <Part id="host" title="What the host sees">
        <p>
          Vercel is the company that hosts this site. Like any host, it gets your IP address, your browser&rsquo;s name, the page you came from, the time, and
          which pages and files of this site you open. It may show me some recent visits. It does not get your PDF, its name or your words.
          Which files load can hint at whether I could read your PDF, but not at what it says.
        </p>
        <p>How long Vercel keeps that is up to Vercel. See <a href="https://vercel.com/legal/privacy-notice">its privacy notice</a>.</p>
        <p>There are no ads and no visitor counters. No AI company gets anything when you use this site.</p>
      </Part>

      <Part id="voice" title="The voice">
        <p>
          The site only uses a voice your browser says is on your device. If there is none, it stays silent and shows the words, because some
          voices send the text to a company to be spoken.
        </p>
      </Part>

      <Part id="chrome" title="The Chrome extension">
        <p>The same rules hold: your PDF is read on your computer and not uploaded. Its reader is packed inside, so it doesn&rsquo;t need this site to work.</p>
        <ul className="lines">
          <li><b>A link you pick.</b> It downloads that PDF from the website that has it. That website sees the request and your IP address, as when you open the link yourself. If it passes the download on to another website, that one sees the same. A website can also see that this extension asked for the file. The extension sends no cookies and no sign-in.</li>
          <li><b>Asking first.</b> It first tries the download without asking you. If Chrome won&rsquo;t let it see the file, or only lets it because of another tab&rsquo;s OK, the extension asks you, for that one site. Then Chrome asks too, but it may skip that for a site you said yes to before. After your yes, the extension downloads the file again, so the website sees another request. If a connection drops, Chrome may also try again by itself. The extension gives the OK back when the download is over. If two of its tabs use that site at once, the last one gives it back. If you close its tab too early, it gives it back the next time you open the extension.</li>
          <li><b>The page you are on.</b> When you press its button, it looks at the address of your open tab to see if it is a PDF. It doesn&rsquo;t read the page or send the address anywhere. After you use the button or the right-click item, Chrome also lets the extension download from the site in that tab without asking, until the tab leaves that site or closes. It still only downloads the PDF you picked.</li>
          <li><b>Your history.</b> The link you pick is part of the address of the tab it opens, so it can stay in your browser history. That tab opens in a normal window, even if you let the extension work in Incognito and picked the link there.</li>
        </ul>
        <p>It saves no settings and no list of files.</p>
      </Part>

      <Part id="students" title="Students’ papers">
        <p>
          Nobody has to say who they are or how old they are. If a paper has a student&rsquo;s name on it, the name stays on your computer with the rest of the
          file. It stays in the fixed PDF, and it can be in the web copy too. If it is in the file&rsquo;s name, it is in the web copy&rsquo;s title too.
        </p>
      </Part>

      <Part id="links" title="Links to other sites">
        <p>If you follow a link from here, that site can see that you came from Read It Over. It can&rsquo;t see your file. Its own rules apply there.</p>
      </Part>

      <Part id="remove" title="Getting something removed">
        <p>
          I hold nothing of yours, so there is nothing for me to delete. To clear your side, close the tab, delete the files you downloaded, take them off
          your browser&rsquo;s list of downloads, and clear this site from your browser&rsquo;s history. If you used the extension, take its page off your
          history too.
        </p>
        <p>That clears the lists you can see. Your browser may keep small traces in its own files for longer.</p>
      </Part>

      <Part id="questions" title="Questions" testId="privacy-contact">
        {REPO_URL ? (
          <p>Ask on <a href={`${REPO_URL}/issues`}>the project&rsquo;s GitHub page</a>. Posts there are public, so please leave out anything private.</p>
        ) : (
          <p>The code of this site will be on GitHub soon. A link for questions will be here then.</p>
        )}
        <p>Last updated December 25, 2026. If the site changes what it does with your file, I will change this page too.</p>
      </Part>
    </main>
  );
}
