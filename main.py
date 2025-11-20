import pygame, sys, math
from copy import deepcopy
import noise

pygame.init()
pygame.display.set_caption('CAP4720 Final Project')

width = 800
height = 800
screen = pygame.display.set_mode((width, height), 0, 32)
clock = pygame.time.Clock()

FOV = 90
FOG = True

# --- Polygon helper functions ---
def offset_polygon(polygon, offset):
    for point in polygon:
        point[0] += offset[0]
        point[1] += offset[1]
        point[2] += offset[2]

def rotate_point(point, pitch, yaw):
    x, y, z = point

    # Pitch: rotate around X
    cos_p = math.cos(pitch)
    sin_p = math.sin(pitch)
    y, z = y * cos_p - z * sin_p, y * sin_p + z * cos_p

    # Yaw: rotate around Y
    cos_y = math.cos(yaw)
    sin_y = math.sin(yaw)
    x, z = x * cos_y + z * sin_y, -x * sin_y + z * cos_y

    return [x, y, z]


def project_polygon(polygon):
    projected_points = []
    for point in polygon:
        x_angle = math.atan2(point[0], point[2])
        y_angle = math.atan2(point[1], point[2])
        x = x_angle / math.radians(FOV) * screen.get_width() + screen.get_width() // 2
        y = y_angle / math.radians(FOV) * screen.get_width() + screen.get_height() // 2
        projected_points.append([x, y])
    return projected_points

def gen_polygon(polygon_base, polygon_data):
    generated_polygon = deepcopy(polygon_base)
    offset_polygon(generated_polygon, [
        -polygon_data['pos'][0],
        -polygon_data['pos'][1],
        -polygon_data['pos'][2]
    ])
    for i in range(len(generated_polygon)):
        generated_polygon[i] = rotate_point(generated_polygon[i], polygon_data['rot'][0], polygon_data['rot'][1])
    return project_polygon(generated_polygon)

# --- Terrain setup ---
square_polygon = [
    [-0.5, 0.5, -0.5],
    [0.5, 0.5, -0.5],
    [0.5, 0.5, 0.5],
    [-0.5, 0.5, 0.5],
]

# Infinite terrain storage
chunks = {}              # (cx, cz): polygon data
render_distance = 25     # chunks around camera
terrain_height_offset = 5

def generate_chunk(cx, cz):
    """Generate a *single* terrain tile centered on (cx, cz)."""
    poly_copy = deepcopy(square_polygon)
    offset_polygon(poly_copy, [cx, terrain_height_offset, cz])

    water = True
    depth = 0

    # Apply Perlin height
    for corner in poly_copy:
        v = noise.pnoise2(corner[0] / 10, corner[2] / 10, octaves=2) * 3
        v2 = noise.pnoise2(corner[0] / 30 + 1000, corner[2] / 30)

        if v < 0:
            depth -= v
            v = 0
        else:
           json water = False

        corner[1] -= v * 4.5

    # Color based on water or land
    if water:
        c = (0, min(255, max(0, 150 - depth * 25)), min(255, max(0, 255 - depth * 25)))
    else:
        c = (30 - v * 10 + v2 * 30, 50 + v2 * 40 + v * 30, 50 + v * 10)

    return [poly_copy, c]


# --- Camera setup ---
poly_data = {'pos': [0, 0, 4.5], 'rot': [0, 0, 0]}
camera_pos = poly_data['pos']
camera_yaw = 0
camera_pitch = 0
sensitivity = 0.003
move_speed = 1

pygame.mouse.set_visible(False)
pygame.event.set_grab(True)

# --- Main loop ---
while True:

    # --- Clear ---
    screen.fill((100, 200, 250))

    # --- Mouse look ---
    mx, my = pygame.mouse.get_rel()
    camera_yaw += mx * sensitivity
    camera_pitch += my * sensitivity
    camera_pitch = max(-math.pi/2+0.01, min(math.pi/2-0.01, camera_pitch))
    poly_data['rot'] = [camera_pitch, camera_yaw, 0]

    # --- Keyboard movement ---
    keys = pygame.key.get_pressed()
    move_dir = [0, 0, 0]
    if keys[pygame.K_w]:
        move_dir[2] -= move_speed
    if keys[pygame.K_s]:
        move_dir[2] += move_speed
    if keys[pygame.K_a]:
        move_dir[0] += move_speed
    if keys[pygame.K_d]:
        move_dir[0] -= move_speed
    if keys[pygame.K_SPACE]:
        move_dir[1] += move_speed
    if keys[pygame.K_LCTRL] or keys[pygame.K_c]:
        move_dir[1] -= move_speed
    if keys[pygame.K_ESCAPE]:
        pygame.quit()
        sys.exit()

    # Rotate movement by yaw
    cos_yaw = math.cos(camera_yaw)
    sin_yaw = math.sin(camera_yaw)
    dx = move_dir[0] * cos_yaw - move_dir[2] * sin_yaw
    dz = move_dir[0] * sin_yaw + move_dir[2] * cos_yaw

    camera_pos[0] += dx
    camera_pos[1] += move_dir[1]
    camera_pos[2] += dz

    # --- Infinite Terrain Generation ---
    cam_cx = int(round(camera_pos[0]))
    cam_cz = int(round(camera_pos[2]))

    needed = set()

    for dx in range(-render_distance, render_distance + 1):
        for dz in range(-render_distance, render_distance + 1):
            coord = (cam_cx + dx, cam_cz + dz)
            needed.add(coord)
            if coord not in chunks:
                chunks[coord] = generate_chunk(coord[0], coord[1])

    # Unload far chunks
    for coord in list(chunks.keys()):
        if coord not in needed:
            del chunks[coord]

    # --- Render terrain ---
    for (cx, cz), (poly, color) in chunks.items():
        render_poly = gen_polygon(poly, poly_data)
        pygame.draw.polygon(screen, color, render_poly)

        # You had a second drawn polygon (foggy white highlight thing)
        # keeping that logic here:
        d = poly[0][1]
        poly2 = deepcopy(render_poly)
        for v in poly2:
            v[1] = 100 - v[1] * 0.2
            v[0] = width - v[0]

        if d < 5:
            pygame.draw.polygon(
                screen,
                (
                    min(max(0, d * 20) + 150, 255),
                    min(max(0, d * 20) + 150, 255),
                    min(max(0, d * 20) + 150, 255)
                ),
                poly2
            )

    # --- Fog overlay ---
    if FOG:
        fog_surf = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        fog_surf.fill((100, 200, 250, 120))
        screen.blit(fog_surf, (0, 0))

    # --- Events ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.quit()
            sys.exit()

    pygame.display.update()
    clock.tick(30)
