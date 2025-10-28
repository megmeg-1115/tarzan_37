# tarzan_37/main.py
import math
import sys
import pygame

pygame.init()

# 画面
WIDTH, HEIGHT = 900, 540
FPS = 60

# ワールド
GROUND_Y = 440
ANCHOR_X, ANCHOR_Y = 220, 120

# 振り子（垂直下=0, 右+, 左-）
L = 260.0
g = 980.0
damp = 0.004
pump_acc = 2.2
omega_limit = 6.0

# 飛行（放物線）
air_g = 1100.0
drag = 0.000
release_boost = 1.80
radius = 18

# 地面摩擦（着地後の転がり短縮）
ground_friction = 0.85
stop_threshold = 22.0

# カメラ（助走中は固定。飛んでから上下追従＋スナップ）
camera_x = 0.0
camera_y = 0.0
cam_lerp = 0.28
cam_snap_px = 260.0

# 距離（px→m）
PX_PER_M = 10.0

# 色
SKY_TOP = (170, 220, 255)
SKY_BOTTOM = (215, 240, 255)
SUN = (255, 230, 170)
MOUNTAIN_FAR = (150, 170, 185)
MOUNTAIN_NEAR = (130, 160, 145)
HILL_FAR = (160, 190, 160)
GRASS = (150, 205, 140)
DIRT = (138, 112, 92)
TREE_TRUNK = (120, 90, 60)
TREE_LEAF = (80, 150, 95)
ROPE = (70, 70, 70)
PLAYER = (255, 185, 185)
TEXT = (40, 40, 40)

def jp_font(size):
    path = pygame.font.match_font('meiryo,ms gothic,arial unicode ms')
    return pygame.font.Font(path, size)

FONT  = jp_font(18)
SMALL = jp_font(14)
BIG   = jp_font(40)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Tarzan Rope Jump")
clock = pygame.time.Clock()

# 状態
theta = math.radians(20.0)
omega = 0.0
swinging = True
flying = False
landed = False

px = ANCHOR_X + L * math.sin(theta)
py = ANCHOR_Y + L * math.cos(theta)
vx, vy = 0.0, 0.0

start_x_world = None
best_distance = 0.0
last_landed_distance = 0.0

# 半透明の雲
cloud_surf_big = pygame.Surface((260, 100), pygame.SRCALPHA)
pygame.draw.ellipse(cloud_surf_big, (255, 255, 255, 120), (0, 20, 200, 60))
pygame.draw.ellipse(cloud_surf_big, (255, 255, 255, 120), (70, 0, 190, 80))
pygame.draw.ellipse(cloud_surf_big, (255, 255, 255, 120), (110, 25, 150, 60))

cloud_surf_small = pygame.Surface((160, 64), pygame.SRCALPHA)
pygame.draw.ellipse(cloud_surf_small, (255, 255, 255, 110), (0, 10, 120, 44))
pygame.draw.ellipse(cloud_surf_small, (255, 255, 255, 110), (40, 0, 120, 54))

def reset_all():
    global theta, omega, swinging, flying, landed
    global px, py, vx, vy, camera_x, camera_y
    global start_x_world, last_landed_distance
    theta = math.radians(20.0)
    omega = 0.0
    swinging = True
    flying = False
    landed = False
    vx, vy = 0.0, 0.0
    px = ANCHOR_X + L * math.sin(theta)
    py = ANCHOR_Y + L * math.cos(theta)
    # 助走中はカメラ固定
    camera_x = max(0.0, px - WIDTH * 0.4)
    camera_y = py - HEIGHT * 0.5
    start_x_world = None
    last_landed_distance = 0.0

def to_screen(wx, wy):
    return int(wx - camera_x), int(wy - camera_y)

def draw_vertical_gradient(top_color, bottom_color):
    r1,g1,b1 = top_color
    r2,g2,b2 = bottom_color
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        r = int(r1 + (r2 - r1) * t)
        g = int(g1 + (g2 - g1) * t)
        b = int(b1 + (b2 - b1) * t)
        pygame.draw.line(screen, (r,g,b), (0, y), (WIDTH, y))

def draw_background():
    # 空
    draw_vertical_gradient(SKY_TOP, SKY_BOTTOM)

    # 太陽
    sun_x = 180 - camera_x * 0.05
    sun_y = 90 - camera_y * 0.05
    pygame.draw.circle(screen, SUN, (int(sun_x), int(sun_y)), 28)

    # 遠景の丘（地平線の連続性）
    hill_base_y = GROUND_Y + 40
    tile_w_hill = 800
    base_x_hill = - (camera_x * 0.12) % tile_w_hill
    for i in range(-2, 8):
        x = base_x_hill + i * tile_w_hill
        poly = [
            to_screen(x, hill_base_y),
            to_screen(x + 160, hill_base_y - 60),
            to_screen(x + 320, hill_base_y - 20),
            to_screen(x + 480, hill_base_y - 80),
            to_screen(x + 640, hill_base_y - 30),
            to_screen(x + 800, hill_base_y),
            to_screen(x + 800, hill_base_y + 600),
            to_screen(x, hill_base_y + 600),
        ]
        pygame.draw.polygon(screen, HILL_FAR, poly)

    # 遠景の山
    tile_w_far = 600
    base_x_far = - (camera_x * 0.10) % tile_w_far
    for i in range(-2, 6):
        x = base_x_far + i * tile_w_far
        poly = [
            to_screen(x + 0,   GROUND_Y - 120),
            to_screen(x + 140, GROUND_Y - 220),
            to_screen(x + 280, GROUND_Y - 140),
            to_screen(x + 420, GROUND_Y - 230),
            to_screen(x + 600, GROUND_Y - 120),
            to_screen(x + 600, GROUND_Y + 800),
            to_screen(x + 0,   GROUND_Y + 800),
        ]
        pygame.draw.polygon(screen, MOUNTAIN_FAR, poly)

    # 近景の山
    tile_w_near = 520
    base_x_near = - (camera_x * 0.22) % tile_w_near
    for i in range(-2, 7):
        x = base_x_near + i * tile_w_near
        poly = [
            to_screen(x + 0,   GROUND_Y - 60),
            to_screen(x + 100, GROUND_Y - 140),
            to_screen(x + 220, GROUND_Y - 80),
            to_screen(x + 360, GROUND_Y - 150),
            to_screen(x + 520, GROUND_Y - 60),
            to_screen(x + 520, GROUND_Y + 800),
            to_screen(x + 0,   GROUND_Y + 800),
        ]
        pygame.draw.polygon(screen, MOUNTAIN_NEAR, poly)

    # 雲
    for i in range(10):
        cx = (i * 360) - (camera_x * 0.28 % 360) + 120
        cy = 40 + (i % 4) * 24 - int(camera_y * 0.12)
        screen.blit(cloud_surf_small, to_screen(cx, cy))
    for i in range(6):
        cx = (i * 520) - (camera_x * 0.18 % 520) + 200
        cy = 120 + (i % 3) * 30 - int(camera_y * 0.08)
        screen.blit(cloud_surf_big, to_screen(cx, cy))

    # 地面（広域）
    pygame.draw.rect(screen, (170, 200, 150), (*to_screen(camera_x - 2000, GROUND_Y - 10), WIDTH + 20000, 40))
    pygame.draw.rect(screen, GRASS, (*to_screen(camera_x - 2000, GROUND_Y + 10), WIDTH + 20000, HEIGHT))
    pygame.draw.rect(screen, DIRT,  (*to_screen(camera_x - 2000, GROUND_Y + 25), WIDTH + 20000, HEIGHT))

    # 着地点周辺のオブジェクト（木・岩）
    draw_env_objects(camera_x, WIDTH)

    # アンカー木
    trunk_x = ANCHOR_X - 12
    pygame.draw.rect(screen, TREE_TRUNK, (*to_screen(trunk_x, GROUND_Y - 300), 24, 300))
    ax, ay = to_screen(ANCHOR_X, ANCHOR_Y)
    pygame.draw.circle(screen, (90, 70, 50), (ax, ay), 6)

def draw_env_objects(cam_x, width):
    first_x = int((cam_x - 2000) // 400) * 400
    last_x  = int((cam_x + width + 2000) // 400) * 400
    for x in range(first_x, last_x + 1, 400):
        idx = (x // 400)
        if idx % 3 == 0:
            draw_tree(x, GROUND_Y)
        elif idx % 5 == 0:
            draw_rock(x, GROUND_Y)

def draw_tree(base_x, ground_y):
    trunk_w = 18
    trunk_h = 120
    pygame.draw.rect(screen, TREE_TRUNK, (*to_screen(base_x - trunk_w//2, ground_y - trunk_h), trunk_w, trunk_h))
    cx, cy = to_screen(base_x, ground_y - trunk_h - 18)
    pygame.draw.circle(screen, TREE_LEAF, (cx, cy), 28)
    pygame.draw.circle(screen, TREE_LEAF, (cx - 22, cy + 10), 24)
    pygame.draw.circle(screen, TREE_LEAF, (cx + 22, cy + 10), 24)

def draw_rock(base_x, ground_y):
    sx, sy = to_screen(base_x, ground_y)
    pygame.draw.ellipse(screen, (90, 90, 95), (sx - 14, sy - 10, 28, 16))
    pygame.draw.ellipse(screen, (120, 120, 125), (sx - 10, sy - 8, 20, 10))

def draw_rope_curved(ax, ay, bx, by, curvature):
    mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy) + 1e-6
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    cx, cy = mx + nx * curvature, my + ny * curvature

    prev = (ax, ay)
    steps = 28
    for i in range(1, steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * cx + t ** 2 * bx
        y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * cy + t ** 2 * by
        pygame.draw.line(screen, ROPE, (int(prev[0]), int(prev[1])), (int(x), int(y)), 3)
        prev = (x, y)

def draw_rope_and_player():
    ax, ay = to_screen(ANCHOR_X, ANCHOR_Y)
    sx, sy = to_screen(px, py)
    curvature = max(-22.0, min(22.0, omega * L * 0.045))
    draw_rope_curved(ax, ay, sx, sy, curvature)
    pygame.draw.circle(screen, PLAYER, (sx, sy), radius)

def draw_player_only():
    sx, sy = to_screen(px, py)
    pygame.draw.circle(screen, PLAYER, (sx, sy), radius)

def draw_ui():
    if start_x_world is None:
        dist_m = 0.0
    else:
        dist_m = max(0.0, (px - start_x_world) / PX_PER_M)
    best_m = best_distance / PX_PER_M
    txt = FONT.render(f"距離: {dist_m:.1f} m   最高: {best_m:.1f} m", True, TEXT)
    screen.blit(txt, (10, 8))
    if swinging:
        msg = SMALL.render("←→でこぐ / スペースで離す / Rでやり直し / ESCで終了", True, TEXT)
        screen.blit(msg, (10, 28))
    if landed:
        center = BIG.render(f"{last_landed_distance / PX_PER_M:.1f} m", True, TEXT)
        screen.blit(center, (WIDTH // 2 - center.get_width() // 2, 60))

def update_camera():
    global camera_x, camera_y
    if flying or landed:
        target_x = px - WIDTH * 0.4
        target_y = py - HEIGHT * 0.5

        if abs(target_x - camera_x) > cam_snap_px:
            camera_x = target_x
        else:
            camera_x += (target_x - camera_x) * cam_lerp

        if abs(target_y - camera_y) > cam_snap_px:
            camera_y = target_y
        else:
            camera_y += (target_y - camera_y) * cam_lerp

        camera_x = max(0.0, camera_x)  # 左端のみ制限（縦は自由）

def step_pendulum(dt, keys):
    global theta, omega, px, py
    alpha = -(g / L) * math.sin(theta)
    if keys[pygame.K_LEFT]:
        alpha -= pump_acc
    if keys[pygame.K_RIGHT]:
        alpha += pump_acc
    alpha -= damp * omega

    omega += alpha * dt
    omega = max(-omega_limit, min(omega, omega_limit))
    theta += omega * dt

    px = ANCHOR_X + L * math.sin(theta)
    py = ANCHOR_Y + L * math.cos(theta)

def release_to_flight():
    global swinging, flying, vx, vy, start_x_world
    swinging = False
    flying = True
    xdot = L * omega * math.cos(theta)
    ydot = -L * omega * math.sin(theta)
    vx = xdot * release_boost
    vy = ydot * release_boost
    start_x_world = px

def step_flight(dt):
    global px, py, vx, vy, landed, last_landed_distance
    vy += air_g * dt
    px += vx * dt
    py += vy * dt

    # 地面
    if py + radius >= GROUND_Y:
        py = GROUND_Y - radius
        vy = 0.0
        vx *= ground_friction
        if abs(vx) < stop_threshold:
            if start_x_world is not None:
                last_landed_distance = max(0.0, px - start_x_world)
            landed = True

def main():
    global swinging, flying, landed, best_distance
    reset_all()
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_r:
                    reset_all()
                elif e.key == pygame.K_SPACE:
                    if swinging:
                        release_to_flight()

        keys = pygame.key.get_pressed()

        if swinging:
            step_pendulum(dt, keys)
        elif flying:
            step_flight(dt)

        if landed and start_x_world is not None:
            if last_landed_distance > best_distance:
                best_distance = last_landed_distance

        update_camera()

        draw_background()
        if swinging:
            draw_rope_and_player()
        else:
            draw_player_only()
        draw_ui()

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
