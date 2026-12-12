import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

def render(path, actors, steps, width=9.2, colors=None):
    n = len(actors)
    xs = [ (i + 0.5) * width / n for i in range(n) ]
    step_h = 0.62
    top = 0.9
    height = top + step_h * (len(steps) + 1)
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, width); ax.set_ylim(height, 0); ax.axis("off")
    pal = colors or ["#dbeafe", "#fef3c7", "#dcfce7", "#fee2e2", "#f3e8ff", "#e0f2fe"]
    bw = min(1.5, width / n - 0.15)
    for i, (x, name) in enumerate(zip(xs, actors)):
        ax.add_patch(FancyBboxPatch((x - bw / 2, 0.08), bw, 0.55, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc=pal[i % len(pal)], ec="#475569", lw=1.2))
        ax.text(x, 0.355, name, ha="center", va="center", fontsize=9.5, fontweight="bold")
        ax.plot([x, x], [0.65, height - 0.1], color="#94a3b8", lw=1, ls=(0, (4, 3)), zorder=0)
    ix = {a: xs[i] for i, a in enumerate(actors)}
    y = top + 0.15
    for k, st in enumerate(steps, 1):
        kind = st[0]
        if kind == "msg":
            _, a, b, text, dashed = (st + (False,))[:5]
            x1, x2 = ix[a], ix[b]
            d = 1 if x2 > x1 else -1
            ax.annotate("", xy=(x2, y + 0.3), xytext=(x1, y + 0.3),
                        arrowprops=dict(arrowstyle="-|>", color="#1e293b", lw=1.3, ls="--" if dashed else "-",
                                        shrinkA=0, shrinkB=0))
            ax.text((x1 + x2) / 2, y + 0.23, f"{k}. {text}", ha="center", va="bottom", fontsize=8.6, color="#0f172a")
        else:  # note on one actor
            _, a, text = st
            w = max(1.9, len(text) * 0.082 + 0.3)
            ax.add_patch(FancyBboxPatch((ix[a] - w / 2, y + 0.08), w, 0.4, boxstyle="round,pad=0.02,rounding_size=0.06",
                                        fc="#fffbeb", ec="#d97706", lw=1))
            ax.text(ix[a], y + 0.28, f"{k}. {text}", ha="center", va="center", fontsize=8.4, color="#78350f")
        y += step_h
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)

M = lambda a, b, t, dashed=False: ("msg", a, b, t, dashed)
N = lambda a, t: ("note", a, t)

render("seq_auth.png",
       ["Browser", "API Gateway", "auth_service", "Redis", "Celery worker"],
       [M("Browser", "API Gateway", "register"),
        M("API Gateway", "auth_service", "forward register"),
        N("auth_service", "validate, hash password, save user"),
        M("auth_service", "Redis", "store verify token"),
        M("auth_service", "Celery worker", "queue verification e-mail", True),
        M("Celery worker", "Browser", "e-mail with verify link", True),
        M("Browser", "auth_service", "open verify link"),
        M("auth_service", "Redis", "check token, mark verified"),
        M("Browser", "API Gateway", "login (platform web)"),
        M("API Gateway", "auth_service", "forward login"),
        M("auth_service", "Browser", "access token + refresh cookie (HttpOnly)", True),
        M("Browser", "API Gateway", "any request with Bearer token"),
        M("API Gateway", "Redis", "blacklist + token version check"),
        M("API Gateway", "auth_service", "forward request")])

render("seq_post.png",
       ["Browser", "API Gateway", "Redis", "blog_service", "MongoDB"],
       [M("Browser", "API Gateway", "createUpload (multipart: fields + images + Bearer)"),
        N("API Gateway", "rate limit, verify JWT"),
        M("API Gateway", "Redis", "blacklist + token version check"),
        M("API Gateway", "blog_service", "forward the same multipart request"),
        N("blog_service", "verify JWT, save image files"),
        M("blog_service", "MongoDB", "insert upload document"),
        M("blog_service", "API Gateway", "success + upload + image URLs", True),
        M("API Gateway", "Browser", "GraphQL JSON response", True),
        M("Browser", "blog_service", "GET image URL (static media)")])
