"""Rock Paper Scissors web game. Run: python rps_game.py  (test: python rps_game.py --test)"""
import json
import random
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CHOICES = ("rock", "paper", "scissors")
BEATS = {"rock": "scissors", "scissors": "paper", "paper": "rock"}
TARGETS = {0: None, 5: 3, 10: 6}  # mode -> wins needed (0 = free play)


def judge(player, computer):
    if player == computer:
        return "draw"
    return "win" if BEATS[player] == computer else "lose"


class Game:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset(0)

    def reset(self, mode):
        if mode not in TARGETS:
            raise ValueError("unknown mode")
        self.mode = mode
        self.score = {"win": 0, "lose": 0, "draw": 0}
        self.champion = None

    def state(self):
        return {**self.score, "rounds": sum(self.score.values()), "mode": self.mode,
                "target": TARGETS[self.mode], "champion": self.champion}

    def play(self, player):
        if player not in CHOICES:
            raise ValueError("unknown choice")
        if self.champion:
            raise ValueError("match is over")
        computer = random.choice(CHOICES)
        result = judge(player, computer)
        self.score[result] += 1
        target = TARGETS[self.mode]
        if target and result != "draw" and self.score[result] == target:
            self.champion = result
        return {"player": player, "computer": computer, "result": result, **self.state()}


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Neon Rock Paper Scissors</title><style>
*{box-sizing:border-box;margin:0}
body{min-height:100vh;font-family:"Trebuchet MS",system-ui,sans-serif;color:#f4f0ff;text-align:center;padding:20px;
background:linear-gradient(145deg,#090a24,#27105a 55%,#062b5c) fixed}
main{max-width:760px;margin:auto}
h1{font-size:clamp(2rem,7vw,3.4rem);margin:12px 0;text-shadow:0 0 18px #a855f7,0 0 40px #22d3ee}
section{animation:in .4s}[hidden]{display:none!important}
p,ul{margin:12px 0;line-height:1.6}ul{list-style:none;padding:0}
button{font:inherit;font-weight:bold;color:inherit;cursor:pointer;background:#1b1650;border:2px solid #8b5cf6;
border-radius:14px;padding:10px 18px;transition:.2s}
button:hover:enabled,button.on{transform:translateY(-3px);border-color:#22d3ee;box-shadow:0 0 20px #22d3ee99}
button:focus-visible{outline:3px solid #fff}button:disabled{opacity:.45;cursor:default}
.row{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin:16px 0}
.score{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;font-size:.85rem}
.score div{background:#0006;border-radius:12px;padding:10px 4px}.score b{display:block;font-size:1.8rem;color:#67e8f9}
.arena{display:flex;justify-content:space-around;align-items:center;margin:20px 0}
.hand{font-size:clamp(4rem,18vw,7rem);filter:drop-shadow(0 0 18px #a855f7)}
.shake .hand{animation:shake .4s infinite}
#msg{min-height:3rem;font-size:clamp(1.5rem,6vw,2.4rem);font-weight:bold}
.win{color:#4ade80;animation:pop .6s}.lose{color:#fb7185;animation:shake .2s 3}.draw{color:#facc15;animation:spin .6s}
.pick button{flex:1;min-width:90px;font-size:1rem;padding:14px 6px}.pick span{display:block;font-size:2.6rem}
@keyframes in{from{opacity:0;transform:translateY(15px)}}
@keyframes pop{50%{transform:scale(1.35)}}
@keyframes shake{25%{transform:translateY(-12px)}75%{transform:translateY(12px)}}
@keyframes spin{from{transform:rotateX(360deg)}}
@media(max-width:420px){body{padding:12px}.score{grid-template-columns:repeat(2,1fr)}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body><main>
<h1>Rock Paper Scissors</h1>
<section id="welcome">
 <div class="hand">✊✋✌️</div>
 <p>Can you beat the computer?</p>
 <ul><li>Rock ✊ beats Scissors ✌️</li><li>Scissors ✌️ beats Paper ✋</li><li>Paper ✋ beats Rock ✊</li>
 <li>Matching choices are a draw.</li><li>Best of 5: first to 3 wins. Best of 10: first to 6 wins.<br>Draws don’t count toward the target.</li></ul>
 <button id="start">Start Game</button>
</section>
<section id="game" hidden>
 <div class="row" id="modes"><button data-mode="0">Free play</button><button data-mode="5">Best of 5</button><button data-mode="10">Best of 10</button></div>
 <div class="score"><div>Player Wins<b id="win">0</b></div><div>Computer Wins<b id="lose">0</b></div><div>Draws<b id="draw">0</b></div><div>Total Rounds<b id="rounds">0</b></div></div>
 <div class="arena" id="arena"><div><div class="hand" id="you">❔</div>You: <span id="youName">waiting</span></div><b>VS</b>
 <div><div class="hand" id="cpu">❔</div>Computer: <span id="cpuName">waiting</span></div></div>
 <div id="msg" aria-live="polite">Make your move</div>
 <p id="final"></p>
 <div class="row pick"><button data-pick="rock"><span>✊</span>Rock</button><button data-pick="paper"><span>✋</span>Paper</button><button data-pick="scissors"><span>✌️</span>Scissors</button></div>
 <div class="row"><button id="again" hidden>Play Again</button><button id="reset">Reset Game</button></div>
</section></main>
<script>
const $=id=>document.getElementById(id), all=s=>document.querySelectorAll(s);
const ICON={rock:"✊",paper:"✋",scissors:"✌️"};
const TEXT={win:"YOU WIN!",lose:"COMPUTER WINS!",draw:"IT'S A DRAW!"};
let busy=false, mode=0, over=false, audio;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
function beep(...notes){
  audio=audio||new (window.AudioContext||window.webkitAudioContext)();
  audio.resume();
  notes.forEach((f,i)=>{const o=audio.createOscillator(),g=audio.createGain(),t=audio.currentTime+i*.12;
    o.frequency.value=f;g.gain.setValueAtTime(.15,t);g.gain.exponentialRampToValueAtTime(.001,t+.15);
    o.connect(g).connect(audio.destination);o.start(t);o.stop(t+.15);});
}
async function api(path,body){
  const r=await fetch(path,{method:"POST",body:JSON.stringify(body)});
  if(!r.ok) throw new Error();
  return r.json();
}
function lock(){
  all("[data-pick]").forEach(b=>b.disabled=busy||over);
  all("#modes button,#reset,#again").forEach(b=>b.disabled=busy);
}
function show(s){
  ["win","lose","draw","rounds"].forEach(k=>$(k).textContent=s[k]);
  over=!!s.champion; $("again").hidden=!over;
  $("final").textContent=over?(s.champion==="win"?"🏆 You won the match!":"🤖 The computer won the match!"):
    s.target?`First to ${s.target} wins takes the match.`:"";
}
function hands(p,c){
  $("you").textContent=ICON[p]||"❔";$("youName").textContent=p||"waiting";
  $("cpu").textContent=ICON[c]||"❔";$("cpuName").textContent=c||"waiting";
}
async function reset(m){
  if(busy)return; busy=true;lock();
  try{
    show(await api("/reset",{mode:m}));mode=m;hands();
    $("msg").className="";$("msg").textContent="Make your move";
    all("#modes button").forEach(b=>b.classList.toggle("on",+b.dataset.mode===m));
  }catch(e){$("msg").textContent="Can’t reach Python. Is the script still running?";}
  busy=false;lock();
}
async function play(pick){
  if(busy||over)return; busy=true;lock();beep(440);
  hands(pick);$("you").textContent="✊";$("cpu").textContent="✊";
  $("msg").className="";$("arena").classList.add("shake");
  try{
    for(const n of [3,2,1]){$("msg").textContent=n;beep(300);await wait(500);}
    const r=await api("/play",{choice:pick});
    hands(r.player,r.computer);show(r);
    $("msg").textContent=TEXT[r.result];$("msg").className=r.result;
    beep(...{win:[523,659,784],lose:[300,220,150],draw:[400,400]}[r.result]);
  }catch(e){$("msg").textContent="Round failed. Check the script, then press Reset Game.";}
  $("arena").classList.remove("shake");busy=false;lock();
}
$("start").onclick=()=>{beep(660);$("welcome").hidden=true;$("game").hidden=false;reset(0);};
all("[data-pick]").forEach(b=>b.onclick=()=>play(b.dataset.pick));
all("#modes button").forEach(b=>b.onclick=()=>reset(+b.dataset.mode));
$("reset").onclick=$("again").onclick=()=>reset(mode);
</script></body></html>"""

game = Game()


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.send(200, PAGE.encode(), "text/html")
        else:
            self.send(404, b"")

    def do_POST(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            with game.lock:
                if self.path == "/play":
                    reply = game.play(data["choice"])
                elif self.path == "/reset":
                    game.reset(data["mode"])
                    reply = game.state()
                else:
                    return self.send(404, b"")
            self.send(200, json.dumps(reply).encode())
        except (ValueError, KeyError, TypeError):
            self.send(400, b'{"error":"bad request"}')

    def log_message(self, *args):
        pass


def test():
    wins = {("rock", "scissors"), ("scissors", "paper"), ("paper", "rock")}
    for p in CHOICES:
        for c in CHOICES:
            expected = "draw" if p == c else "win" if (p, c) in wins else "lose"
            assert judge(p, c) == expected, (p, c)
    original = random.choice
    try:
        random.choice = lambda _: "scissors"
        g = Game()
        for mode, need in ((5, 3), (10, 6)):
            for pick, result in (("rock", "win"), ("paper", "lose")):
                g.reset(mode)
                g.play("scissors")  # a draw must not end or advance the match
                for _ in range(need):
                    assert g.champion is None
                    g.play(pick)
                assert g.champion == result and g.state()["rounds"] == need + 1
                try:
                    g.play(pick)
                    raise AssertionError("played after match ended")
                except ValueError:
                    pass
        g.reset(0)
        for _ in range(20):
            g.play("rock")
        assert g.champion is None and g.score["win"] == 20
        g.reset(0)
        assert g.state()["rounds"] == 0
    finally:
        random.choice = original
    print("All tests passed")


def main():
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    except OSError:  # port 8000 busy: use any free port
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Game running at {url}  (Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    test() if "--test" in sys.argv else main()
