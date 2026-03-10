이 Dribbble 샷은 glassmorphism, soft gradient, dark navy base, lavender/indigo accent, 그리고 orange highlight가 핵심이네. Dribbble 페이지 설명도 “clean, glassmorphic layout with soft gradients”라고 소개하고 있고, 공개된 팔레트에 #ECF0F8, #9CA7DE, #05060B, #4D506E, #6C72AC, #EC630D가 포함되어 있어.

아래는 **“구조 잡기용 스켈레톤 HTML + CSS”**야.
실제 기능 없이, 레이아웃/무드만 빠르게 복제 가능한 베이스로 만들었어.

<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI Dashboard Skeleton</title>
  <style>
    :root {
      --bg: #05060B;
      --panel: rgba(255, 255, 255, 0.06);
      --panel-strong: rgba(255, 255, 255, 0.1);
      --border: rgba(255, 255, 255, 0.12);

      --text: #ECF0F8;
      --muted: #A9B1C7;

      --primary: #9CA7DE;
      --primary-2: #6C72AC;
      --line: #4D506E;
      --accent: #EC630D;

      --shadow: 0 20px 60px rgba(0, 0, 0, 0.35);
      --blur: blur(18px);
      --radius-xl: 28px;
      --radius-lg: 22px;
      --radius-md: 16px;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    body {
      min-height: 100vh;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(156, 167, 222, 0.22), transparent 28%),
        radial-gradient(circle at top right, rgba(236, 99, 13, 0.14), transparent 18%),
        linear-gradient(180deg, #0b0d17 0%, #05060B 100%);
      padding: 24px;
    }

    .dashboard {
      display: grid;
      grid-template-columns: 88px 1.4fr 0.95fr;
      gap: 20px;
      min-height: calc(100vh - 48px);
    }

    .glass {
      background: var(--panel);
      border: 1px solid var(--border);
      box-shadow: var(--shadow);
      backdrop-filter: var(--blur);
      -webkit-backdrop-filter: var(--blur);
    }

    /* Sidebar */
    .sidebar {
      border-radius: 28px;
      padding: 18px 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 16px;
    }

    .logo {
      width: 52px;
      height: 52px;
      border-radius: 18px;
      background: linear-gradient(135deg, var(--primary), var(--primary-2));
      box-shadow: inset 0 1px 0 rgba(255,255,255,0.25);
    }

    .nav {
      display: flex;
      flex-direction: column;
      gap: 12px;
      margin-top: 10px;
      width: 100%;
      align-items: center;
    }

    .nav-btn {
      width: 52px;
      height: 52px;
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid transparent;
    }

    .nav-btn.active {
      background: rgba(156, 167, 222, 0.15);
      border-color: rgba(156, 167, 222, 0.35);
      box-shadow: 0 0 0 1px rgba(156, 167, 222, 0.15) inset;
    }

    .sidebar-bottom {
      margin-top: auto;
      width: 52px;
      height: 52px;
      border-radius: 18px;
      background: rgba(236, 99, 13, 0.14);
      border: 1px solid rgba(236, 99, 13, 0.28);
    }

    /* Main */
    .main {
      display: grid;
      grid-template-rows: auto auto 1fr;
      gap: 20px;
    }

    .topbar {
      border-radius: var(--radius-xl);
      padding: 18px 22px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }

    .search {
      width: 320px;
      height: 48px;
      border-radius: 16px;
      background: rgba(255,255,255,0.04);
      border: 1px solid var(--border);
    }

    .top-actions {
      display: flex;
      gap: 12px;
      align-items: center;
    }

    .chip,
    .icon-btn,
    .avatar {
      border-radius: 16px;
      background: rgba(255,255,255,0.04);
      border: 1px solid var(--border);
    }

    .chip {
      width: 96px;
      height: 42px;
    }

    .icon-btn {
      width: 42px;
      height: 42px;
    }

    .avatar {
      width: 42px;
      height: 42px;
      border-radius: 50%;
    }

    .hero {
      border-radius: var(--radius-xl);
      padding: 28px;
      min-height: 220px;
      position: relative;
      overflow: hidden;
      background:
        radial-gradient(circle at 80% 20%, rgba(156, 167, 222, 0.22), transparent 25%),
        linear-gradient(135deg, rgba(255,255,255,0.08), rgba(255,255,255,0.03));
      border: 1px solid var(--border);
      box-shadow: var(--shadow);
      backdrop-filter: var(--blur);
      -webkit-backdrop-filter: var(--blur);
    }

    .hero::after {
      content: "";
      position: absolute;
      right: -20px;
      bottom: -30px;
      width: 220px;
      height: 220px;
      border-radius: 50%;
      background: radial-gradient(circle, rgba(236,99,13,0.18), transparent 60%);
      pointer-events: none;
    }

    .hero-title {
      width: 240px;
      height: 24px;
      border-radius: 999px;
      background: rgba(255,255,255,0.14);
      margin-bottom: 16px;
    }

    .hero-subtitle {
      width: 420px;
      max-width: 70%;
      height: 14px;
      border-radius: 999px;
      background: rgba(255,255,255,0.08);
      margin-bottom: 10px;
    }

    .hero-subtitle.small {
      width: 300px;
    }

    .hero-actions {
      display: flex;
      gap: 12px;
      margin-top: 28px;
    }

    .btn-primary,
    .btn-secondary {
      height: 46px;
      border-radius: 16px;
      border: 1px solid transparent;
    }

    .btn-primary {
      width: 140px;
      background: linear-gradient(135deg, var(--primary), var(--primary-2));
    }

    .btn-secondary {
      width: 110px;
      background: rgba(255,255,255,0.05);
      border-color: var(--border);
    }

    .content-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
    }

    .card {
      border-radius: var(--radius-lg);
      padding: 20px;
      min-height: 220px;
    }

    .card-header {
      display: flex;
      justify-content: space-between;
      margin-bottom: 18px;
    }

    .title-line {
      width: 120px;
      height: 16px;
      border-radius: 999px;
      background: rgba(255,255,255,0.12);
    }

    .mini-line {
      width: 48px;
      height: 12px;
      border-radius: 999px;
      background: rgba(255,255,255,0.07);
    }

    .stat-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 14px;
    }

    .stat {
      min-height: 86px;
      border-radius: 18px;
      background: rgba(255,255,255,0.035);
      border: 1px solid rgba(255,255,255,0.06);
      padding: 14px;
    }

    .stat .line1,
    .stat .line2 {
      border-radius: 999px;
      background: rgba(255,255,255,0.1);
    }

    .stat .line1 {
      width: 52px;
      height: 12px;
      margin-bottom: 14px;
    }

    .stat .line2 {
      width: 90px;
      height: 22px;
    }

    .chart {
      margin-top: 16px;
      height: 120px;
      border-radius: 18px;
      background:
        linear-gradient(180deg, rgba(156,167,222,0.10), transparent),
        rgba(255,255,255,0.03);
      border: 1px solid rgba(255,255,255,0.05);
      position: relative;
      overflow: hidden;
    }

    .chart::before {
      content: "";
      position: absolute;
      inset: 0;
      background:
        linear-gradient(to right, transparent 0%, transparent 10%, rgba(255,255,255,0.03) 10%, rgba(255,255,255,0.03) 11%, transparent 11%, transparent 100%),
        linear-gradient(to top, rgba(255,255,255,0.03) 1px, transparent 1px);
      background-size: 80px 100%, 100% 28px;
    }

    /* Right panel */
    .right {
      display: grid;
      grid-template-rows: 1.15fr 0.85fr;
      gap: 20px;
    }

    .assistant-panel,
    .schedule-panel {
      border-radius: var(--radius-xl);
      padding: 22px;
      position: relative;
      overflow: hidden;
    }

    .assistant-panel::before {
      content: "";
      position: absolute;
      top: -80px;
      right: -60px;
      width: 240px;
      height: 240px;
      border-radius: 50%;
      background: radial-gradient(circle, rgba(156,167,222,0.18), transparent 60%);
      pointer-events: none;
    }

    .assistant-badge {
      width: 84px;
      height: 84px;
      border-radius: 24px;
      margin-bottom: 18px;
      background:
        radial-gradient(circle at 30% 30%, rgba(255,255,255,0.35), transparent 30%),
        linear-gradient(135deg, rgba(156,167,222,0.9), rgba(108,114,172,0.65));
      box-shadow: inset 0 1px 0 rgba(255,255,255,0.24);
    }

    .assistant-line {
      height: 14px;
      border-radius: 999px;
      background: rgba(255,255,255,0.1);
      margin-bottom: 10px;
    }

    .assistant-line.w1 { width: 140px; height: 18px; }
    .assistant-line.w2 { width: 100%; }
    .assistant-line.w3 { width: 90%; }
    .assistant-line.w4 { width: 72%; }

    .prompt-box {
      margin-top: 20px;
      height: 88px;
      border-radius: 20px;
      background: rgba(255,255,255,0.04);
      border: 1px solid var(--border);
    }

    .schedule-list {
      display: grid;
      gap: 14px;
      margin-top: 18px;
    }

    .schedule-item {
      height: 72px;
      border-radius: 18px;
      background: rgba(255,255,255,0.035);
      border: 1px solid rgba(255,255,255,0.06);
      display: grid;
      grid-template-columns: 54px 1fr 30px;
      align-items: center;
      gap: 12px;
      padding: 0 14px;
    }

    .time-pill {
      width: 54px;
      height: 40px;
      border-radius: 14px;
      background: rgba(236, 99, 13, 0.14);
      border: 1px solid rgba(236, 99, 13, 0.25);
    }

    .schedule-lines > div {
      height: 10px;
      border-radius: 999px;
      background: rgba(255,255,255,0.1);
      margin-bottom: 8px;
    }

    .schedule-lines > div:first-child { width: 68%; }
    .schedule-lines > div:last-child  { width: 42%; margin-bottom: 0; }

    .dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: var(--primary);
      justify-self: end;
    }

    @media (max-width: 1200px) {
      .dashboard {
        grid-template-columns: 88px 1fr;
      }
      .right {
        grid-column: 1 / -1;
        grid-template-columns: 1fr 1fr;
        grid-template-rows: none;
      }
    }

    @media (max-width: 860px) {
      .dashboard {
        grid-template-columns: 1fr;
      }

      .sidebar {
        flex-direction: row;
        justify-content: space-between;
        align-items: center;
        min-height: auto;
      }

      .nav {
        flex-direction: row;
        width: auto;
        margin-top: 0;
      }

      .sidebar-bottom {
        margin-top: 0;
      }

      .content-grid,
      .right {
        grid-template-columns: 1fr;
      }

      .topbar {
        flex-direction: column;
        align-items: stretch;
        gap: 14px;
      }

      .search {
        width: 100%;
      }
    }
  </style>
</head>
<body>
  <div class="dashboard">
    <!-- Sidebar -->
    <aside class="sidebar glass">
      <div class="logo"></div>

      <nav class="nav">
        <div class="nav-btn active"></div>
        <div class="nav-btn"></div>
        <div class="nav-btn"></div>
        <div class="nav-btn"></div>
      </nav>

      <div class="sidebar-bottom"></div>
    </aside>

    <!-- Main area -->
    <main class="main">
      <section class="topbar glass">
        <div class="search"></div>
        <div class="top-actions">
          <div class="chip"></div>
          <div class="icon-btn"></div>
          <div class="icon-btn"></div>
          <div class="avatar"></div>
        </div>
      </section>

      <section class="hero">
        <div class="hero-title"></div>
        <div class="hero-subtitle"></div>
        <div class="hero-subtitle small"></div>

        <div class="hero-actions">
          <div class="btn-primary"></div>
          <div class="btn-secondary"></div>
        </div>
      </section>

      <section class="content-grid">
        <div class="card glass">
          <div class="card-header">
            <div class="title-line"></div>
            <div class="mini-line"></div>
          </div>

          <div class="stat-grid">
            <div class="stat">
              <div class="line1"></div>
              <div class="line2"></div>
            </div>
            <div class="stat">
              <div class="line1"></div>
              <div class="line2"></div>
            </div>
            <div class="stat">
              <div class="line1"></div>
              <div class="line2"></div>
            </div>
            <div class="stat">
              <div class="line1"></div>
              <div class="line2"></div>
            </div>
          </div>
        </div>

        <div class="card glass">
          <div class="card-header">
            <div class="title-line"></div>
            <div class="mini-line"></div>
          </div>
          <div class="chart"></div>
        </div>
      </section>
    </main>

    <!-- Right panel -->
    <aside class="right">
      <section class="assistant-panel glass">
        <div class="assistant-badge"></div>
        <div class="assistant-line w1"></div>
        <div class="assistant-line w2"></div>
        <div class="assistant-line w3"></div>
        <div class="assistant-line w4"></div>
        <div class="prompt-box"></div>
      </section>

      <section class="schedule-panel glass">
        <div class="title-line"></div>
        <div class="schedule-list">
          <div class="schedule-item">
            <div class="time-pill"></div>
            <div class="schedule-lines">
              <div></div>
              <div></div>
            </div>
            <div class="dot"></div>
          </div>

          <div class="schedule-item">
            <div class="time-pill"></div>
            <div class="schedule-lines">
              <div></div>
              <div></div>
            </div>
            <div class="dot"></div>
          </div>

          <div class="schedule-item">
            <div class="time-pill"></div>
            <div class="schedule-lines">
              <div></div>
              <div></div>
            </div>
            <div class="dot"></div>
          </div>
        </div>
      </section>
    </aside>
  </div>
</body>
</html>
포인트

이 스켈레톤은 원본의 느낌을 따라가되, 아래 요소만 먼저 잡아둔 상태야:

좌측 slim sidebar

상단 search + actions

중앙 hero panel

하단 metric/cards

우측 AI assistant panel + schedule panel

dark + frosted glass + soft purple/orange glow

Priority order: 1) design tokens, 2) primitives, 3) reusable components, 4) demo page.

- Do not use random hex values inside components if a token should exist.
- Do not put all styling logic into one monolithic file.
- Prefer semantic names over screenshot-copy naming.