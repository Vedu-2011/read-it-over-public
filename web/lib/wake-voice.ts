/** An iPhone or iPad lets a page speak only once a press has started the voice itself. The sample opens first and speaks
 *  after that, too late to count as the press, so it stayed silent there. This starts the voice inside the first press,
 *  with nothing to say, and every later line is allowed. Plain script in the page's head, so it also works for a press
 *  that comes before the page's code has loaded. Only Apple's browsers need it (on an iPhone, all of them are). */
export const WAKE_VOICE = `(function(){if(navigator.vendor!=="Apple Computer, Inc."||!window.speechSynthesis||!window.SpeechSynthesisUtterance)return;addEventListener("click",function(){var s=window.speechSynthesis;if(s.speaking)return;s.speak(new SpeechSynthesisUtterance(""));s.cancel()},{capture:true,once:true})})()`;
