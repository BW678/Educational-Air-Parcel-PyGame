import random
import sys
import pygame

# Initialize Pygame & Font Module
pygame.init()
pygame.font.init()
WIDTH, HEIGHT = 500, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Parcel Ascent")
clock = pygame.time.Clock()

# Cool (pun intended) unintended behavior:
# o You can recreate what occurs near the tropopause by sitting around and bouncing up and 
#   down between an unstable layer and an inversion layer, which also signifies what happens in a 
#   thunderstorm at the tropopause. These oscillations actually end up mimicing the 
#   Brunt–Väisälä frequency, however in real life of course these only really explain oscillation 
#   in stable environments whereas the game physics are more arcadey-here, and thus are observed differently.
#
#
# Equations/Concepts included:
#
# Temp changes:
# Most of the physics in the game relies entirely on temp differences and buoyancy. 
# When rising quickly, like in real life, your parcel will end up gaining a large 
# thermal gradient/difference with the surrounding environment, allowing it to rise 
# more violently. This allows you to break past inversions if given enough momentum. 
# This also means if you sit around, your parcel will eventually equalize with the 
# surrounding environment, and sometimes not even the latent heat boost from the 
# spacebar will save you.
# parcel_temp += (env_temp - parcel_temp) * THERMAL_DILUTION_CONSTANT (not in a zone)
# parcel_temp -= (INTERNAL_COOLING * edge_penalty (in_zone and not is_inversion)
#
# Spacebar temperature boost:
# A more arcadey mechanic at face value, injects MAX_HEAT_PER_BOOST (current 2.5 Kelvin) into the parcel
# to get it to start rising. Also gives a velocity kick, which is explained in the unrealistic aspects
# section below.
#
# Bouyancy and archimedes principle: a_b = g(parcel_temp - env_temp)/(env_temp)
# buoyancy_acceleration = (temp_diff / env_temp) * BOUYANCY_SCALE
# Where bouyancy scale is just gravity but *100 for the math to work
#
# Environmental Lapse Rate changes/ parcel temp cooling: 
# Concepts: env_temp = ENV_START_TEMP - (current_alt * ENV_LAPSE_PX) (plus INVERSION_TEMP_INCREMENT 
# in inversions) and motion updates parcel_temp using DRY_LAPSE_PX (0.0010) before lcl_triggered 
# and MOIST_LAPSE_PX (0.0006) once lcl_triggered is True.
#
# LCL and Latent Heating:
# When a lifting parcel reaches saturation/condensation at the LCL, 
# water vapor condenses and releases latent heat, 
# reducing the cooling rate with height (lapse_rate_moist < Lapse_rate_dry)
# and adding LCL_HEAT_BOOST (3.0 K) and SPACEBAR_VEL_KICK once, then from then on it
# switches to MOIST_LAPSE_PX, and adds LATENT_HEAT_BOOST (0.25) inside unstable zones 
# (while the spacebar adds MAX_HEAT_PER_BOOST = 2.5 K).
#
# Static stability:
# In code, like in reality, depends on how environmental temperature/potential temperature changes with height:
# In the inversion, dT_e/dz > 0, acting as the cap/force that makes the parcel fall back down
# Inversions raise env_temp by INVERSION_TEMP_INCREMENT, apply INVERSION_DRAG, and add extra downward pull when temp_diff < 0
#
# Entrainment:
# Entrainment occurs if you are around the edge of a boost/slow down parcel, although it is not entirely
# scientifically accurate, as instead of having different regions that change the buoyancy, it simply 
# changes the rate of the acceleration from buoyancy and the rate the parcels temperature changes/mixes.
#
# Quadratic atmospheric drag:
# Adapts the quadratic atmospheric drag equation to simulate more accurate drag, is modified by 
# the inversion drag constant if in those regions (extra drag, which is how the game handles the 
# inversions on top of the change in temperature to make it more difficult)
#
#
# Unrealistic bits that make the game more fun/playable:
#
# The balloon does not expand/pop, as I wanted an infinite game loop.
# In another project, I would consider making a start and end on the ground 
# and in space where the goal is to get the balloon all the way up there, and
# as well create an actual game map instead of randomness to make it more of a 
# true platformer, however this was just a fun little final project for a class
# and thus was not the goal of the project. Maybe in a future one however I would
# create that, and leave this in as the infinite game mode. 
#
# Air density also does not change for the same reasons.
# On this note however I did add in that after 600 meters, you reach the 
# moist adiabatic lapse rate, supposing this is the LCL. Makes it a tiny bit more realistic
# without altering the infinite loop that the game is supposed to have too much.
#
# There is a speed limit the game caps you to so that the parcel doesnt shoot up way too fast, 
# then end up in an area that is much cooler and thus infinitely rise.
#
# Gravity also does not change, however to be honest for our atmosphere it doesn't change
# that much anyhow until you break well past the troposphere into what is considered space.
# 
# The spacebar also adds not just temperature but a small velocity boost, 
# as otherwise there would be too much delay in the physics to actually save you from falling
#
# To address the elephant in the room, the little orbs are just there to make the game a little 
# more fun and playable, and artifically add heat content to your parcel.
#
# Future ideas: package into .apk or otherwise easy to run script, add different game modes (easy-hard),
# add infnite mode vs. escape the atmosphere mode

## Constants
# Physics
GRAVITY = 0.22                 # Downward pull outside thermals
UPDRAFT_STRENGTH = 0.35         # Base lift acceleration in unstable thermals
INVERSION_DRAG = 0.65           # Downward resistance in inversion zones (orig .55)
QUADRATIC_DRAG_CONSTANT = 0.00235 # Fluid drag proportional to v^2
BOUYANCY_SCALE = GRAVITY * 100   # Multiplier converting temperature delta to lift, based on gravity
THERMAL_DILUTION_CONSTANT = 0.045 # Mixing/dilution rate outside thermals
INTERNAL_COOLING = 0.015        # Internal cooling rate inside thermals

DRY_LAPSE_PX = 0.0010           # Dry adiabatic parcel cooling per pixel risen
MOIST_LAPSE_PX = 0.0006         # Moist adiabatic cooling once cloudy
ENV_LAPSE_PX = 0.00065          # Environmental lapse rate

PARCEL_START_TEMP = 288.0       # Initial parcel temperature in Kelvin (neutrally buoyant)
ENV_START_TEMP = 288.0          # Initial environmental temperature in Kelvin
INVERSION_TEMP_INCREMENT = 1.2  # Temperature increment inside inversion layers

LCL_ALTITUDE = 600              # Altitude threshold for Lifting Condensation Level
LCL_HEAT_BOOST = 3.0            # Temperature boost upon reaching cloud base
LATENT_HEAT_BOOST = 0.25        # Sustained buoyancy boost after cloud formation

# Player Movement
HORIZ_SPEED = 6                 # Left/right movement velocity
INITIAL_PLAYER_VEL = -4.0       # Starting upward push when resetting game
MAX_UPWARD_VEL = -30            # Terminal velocity cap going up
MAX_DOWNWARD_VEL = 6.0          # Terminal velocity cap falling down
JUMP_BOOST_ORB = -9.5           # Upward velocity when collecting yellow booster orbs

BOOST_SPEED_CAP = -25.0         # Temporary high speed cap when burning fuel
BOOST_DURATION = 20             # Frames the high speed cap lasts
SPACEBAR_VEL_KICK = 7           # Instant upward impulse when burning fuel

# Game Rules
THERMAL_CAP = 15.0              # Max temperature boost above environment from spacebar
MAX_HEAT_PER_BOOST = 2.5        # Heat (Kelvin) added per spacebar press
BURN_COOLDOWN_FRAMES = 60       # Cooldown frames for convective heating (1 second at 60 FPS)
GAME_OVER_FRAMES = 250          # Frames without zone interaction before game over
ORB_SCORE = 1                   # Score increment multiplier
ORB_HEAT_BONUS = 5.0            # Heat bonus (Kelvin) when collecting yellow orbs
CLOUD_COUNT = 6                 # Number of clouds that spawn

# Fonts that can be used, tested on Windows
# Note: can leave uncommented if so wish, just applies whatever one is on the bottom
FONT_TYPE = "impact"            # Orig font used, impact for more blocky look, not very good tho tbh
FONT_TYPE = "TIMES"             # Decent
FONT_TYPE = "SYMBOL"            # Funny, you should try this one at least once
FONT_TYPE = "Calibri"           # Font used, monospace for retro more readable look
FONT_TYPE = "Serif"             # Compatible
FONT_TYPE = "Magneto"           # POV your in a diner in the 1950's
FONT_TYPE = "ARIAL"             # Gross, but compatible. Tbh "" is prob better than this tho
FONT_TYPE = "Monospace"         # Font used, monospace for retro more readable look


# My favorites
FONT_TYPE = "Consolas"          
FONT_TYPE = "Courier New"
FONT_TYPE = "ink free"


# Colors
BG = (150, 200, 255)
PLAYER_COLOR = (255, 255, 255)
PAYLOAD_COLOR = (200, 200, 200)
ZONE_UNSTABLE = (78, 0, 196)  
ZONE_INVERSION = (230, 126, 34) 
ORB_COLOR = (241, 196, 15)
SUN_COLOR = (255, 240, 100)        
BTN_COLOR = (65, 131, 215)
BTN_HOVER = (92, 151, 232)
TEXT_COLOR = (245, 245, 245)


def draw_text(surface, text, center_x, center_y, size=24, color=TEXT_COLOR):
  font = pygame.font.SysFont(FONT_TYPE, size)
  text_surface = font.render(text.upper(), True, color)
  text_rect = text_surface.get_rect(center=(center_x, center_y))
  surface.blit(text_surface, text_rect)


def draw_button(surface, rect, text, mouse_pos):
  color = BTN_HOVER if rect.collidepoint(mouse_pos) else BTN_COLOR
  pygame.draw.rect(surface, color, rect, border_radius=8)
  pygame.draw.rect(surface, TEXT_COLOR, rect, width=2, border_radius=8)
  draw_text(surface, text, rect.centerx, rect.centery, size=24)


# Game state setup
STATE_START = "START"
STATE_PLAYING = "PLAYING"
STATE_GAMEOVER = "GAMEOVER"
game_state = STATE_START

# UI Buttons
play_btn = pygame.Rect(WIDTH // 2 - 90, HEIGHT // 2 + 60, 180, 50)
replay_btn = pygame.Rect(WIDTH // 2 - 105, HEIGHT // 2 + 40, 210, 55)

# Start new game function
def reset_game():
  global player_x, player_world_y, player_vel_y, start_world_y, zones, orbs, score, max_height, frames_without_zone, lcl_triggered, parcel_temp, env_temp, burn_cooldown, spacebar_counter, temp_injected, boost_timer, background_clouds

  player_x = WIDTH // 2 - 15
  start_world_y = HEIGHT - 150
  player_world_y = start_world_y
  player_vel_y = INITIAL_PLAYER_VEL
  score = 0
  max_height = 0
  frames_without_zone = 0
  lcl_triggered = False
  parcel_temp = PARCEL_START_TEMP
  env_temp = ENV_START_TEMP
  burn_cooldown = 0
  spacebar_counter = 0
  temp_injected = 0
  boost_timer = 0

  zones = [
      {
          "rect": pygame.Rect(WIDTH // 2 - 90, start_world_y - 70, 180, 110),
          "type": "UNSTABLE",
      },
      {
          "rect": pygame.Rect(
              random.randint(20, WIDTH - 160), start_world_y - 230, 140, 90
          ),
          "type": "UNSTABLE",
      },
      {
          "rect": pygame.Rect(
              random.randint(20, WIDTH - 160), start_world_y - 390, 140, 90
          ),
          "type": "INVERSION" if random.random() < 0.3 else "UNSTABLE",
      },
      {
          "rect": pygame.Rect(
              random.randint(20, WIDTH - 160), start_world_y - 550, 140, 90
          ),
          "type": "INVERSION" if random.random() < 0.4 else "UNSTABLE",
      },
  ]

  orbs = [
      pygame.Rect(random.randint(40, WIDTH - 40), start_world_y - 150, 22, 22),
      pygame.Rect(random.randint(40, WIDTH - 40), start_world_y - 470, 22, 22),
  ]

  # Redraws clouds
  background_clouds = []
  for _ in range(CLOUD_COUNT):
    background_clouds.append({
        "x": random.randint(20, WIDTH - 100),
        "world_y": random.randint(-2000, start_world_y),
        "width": random.randint(60, 120),
        "height": random.randint(25, 45),
        "speed_factor": random.uniform(0.2, 0.5) 
    })


# Weather balloon dimensions
player_width, player_height = 26, 40
reset_game()

running = True
while running:
  mouse_pos = pygame.mouse.get_pos()
  screen.fill(BG)

  for event in pygame.event.get():
    if event.type == pygame.QUIT:
      running = False

    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
      if game_state == STATE_START and play_btn.collidepoint(mouse_pos):
        reset_game()
        game_state = STATE_PLAYING
      elif game_state == STATE_GAMEOVER and replay_btn.collidepoint(mouse_pos):
        reset_game()
        game_state = STATE_PLAYING

    # Convective heating
    if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
      if game_state == STATE_PLAYING and burn_cooldown == 0:
        target_temp = min(parcel_temp + MAX_HEAT_PER_BOOST, env_temp + THERMAL_CAP)
        actual_heat_added = target_temp - parcel_temp
        parcel_temp = target_temp
        
        # Give velocity kick to counteract slow change in velocity with heat input
        player_vel_y -= SPACEBAR_VEL_KICK
        
        spacebar_counter += 1
        temp_injected += actual_heat_added 
        boost_timer = BOOST_DURATION 
        burn_cooldown = BURN_COOLDOWN_FRAMES

    if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
          if game_state == STATE_PLAYING:
            reset_game()
          if game_state == STATE_GAMEOVER:
            reset_game()
            game_state = STATE_PLAYING

# Start screen
  if game_state == STATE_START:
    draw_text(screen, "PARCEL ASCENT", WIDTH // 2, HEIGHT // 2 - 135, size=32)

    # How to play
    draw_text(screen, "HOW TO PLAY", WIDTH // 2, HEIGHT // 2 - 85, size=18)
    draw_text(
        screen, "A + D OR LEFT + RIGHT: MOVE", WIDTH // 2, HEIGHT // 2 - 55, size=13
    )
    draw_text(
        screen, "SPACEBAR: CONVECTIVE HEAT", WIDTH // 2, HEIGHT // 2 - 35, size=13
    )
    draw_text(
        screen,
        "MOVE INTO UNSTABLE PARCELS",
        WIDTH // 2,
        HEIGHT // 2 - 15,
        size=13,
    )
    draw_text(
        screen, "AVOID ORANGE INVERSIONS", WIDTH // 2, HEIGHT // 2 + 5, size=13
    )
    draw_text(
            screen,
            "PRESS R TO RESTART",
            WIDTH // 2,
            HEIGHT // 2 + 25,
            size=13,
        )

    draw_button(screen, play_btn, "PLAY", mouse_pos)

# In-game behavior
  elif game_state == STATE_PLAYING:
    # Cooldown timer 
    if burn_cooldown > 0:
      burn_cooldown -= 1

    # Horiz controls
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
      player_x -= HORIZ_SPEED
    if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
      player_x += HORIZ_SPEED

    player_x = max(0, min(WIDTH - player_width, player_x))

    camera_y = player_world_y - (HEIGHT - 150)
    screen_player_y = player_world_y - camera_y

    # Background, clouds are paralaxed
    sun_screen_y = 100 + (camera_y * 0.1) 
    pygame.draw.circle(screen, SUN_COLOR, (WIDTH - 70, int(max(50, min(HEIGHT - 50, sun_screen_y)))), 35)

    for cloud in background_clouds:
      screen_cloud_y = cloud["world_y"] - (camera_y * cloud["speed_factor"])
      if -100 < screen_cloud_y < HEIGHT + 100:
        cloud_rect = pygame.Rect(cloud["x"], screen_cloud_y, cloud["width"], cloud["height"])
        pygame.draw.ellipse(screen, (245, 245, 250), cloud_rect)
        
      if screen_cloud_y > HEIGHT + 100:
        cloud["world_y"] = camera_y - random.randint(200, 400)
        cloud["x"] = random.randint(10, WIDTH - 120)

    player_rect = pygame.Rect(
        int(player_x), int(screen_player_y), player_width, player_height
    )

    current_alt = max_height

    active_zone = None
    in_zone = False
    is_inversion = False

    for z_dict in zones:
      z_rect = z_dict["rect"]
      r = pygame.Rect(z_rect.x, z_rect.y - camera_y, z_rect.width, z_rect.height)
      if player_rect.colliderect(r):
        in_zone = True
        active_zone = z_dict
        is_inversion = z_dict["type"] == "INVERSION"
        break

    layer_name = "INVERSION" if is_inversion else "UNSTABLE"

    edge_penalty = 1.0
    if active_zone:
      zone_center_x = (
          active_zone["rect"].x + active_zone["rect"].width / 2
      )
      distance_from_center = abs(player_x + player_width / 2 - zone_center_x)
      if distance_from_center > (active_zone["rect"].width * 0.3):
        edge_penalty = 0.65

    for orb in orbs:
      if player_rect.colliderect(
          pygame.Rect(orb.x, orb.y - camera_y, orb.width, orb.height)
      ):
        player_vel_y = JUMP_BOOST_ORB
        score += ORB_SCORE
        frames_without_zone = 0
        parcel_temp += ORB_HEAT_BONUS
        orb.y = player_world_y - random.randint(250, 400)
        orb.x = random.randint(30, WIDTH - 50)

    env_temp = ENV_START_TEMP - (current_alt * ENV_LAPSE_PX)
    if is_inversion:
      env_temp += INVERSION_TEMP_INCREMENT   # warm inversion layer

    # LCL, gives small boost when hit 
    latent_heat_boost = 0.0
    if current_alt >= LCL_ALTITUDE:
      if not lcl_triggered:
        player_vel_y -= SPACEBAR_VEL_KICK
        parcel_temp += LCL_HEAT_BOOST
        lcl_triggered = True
      latent_heat_boost = LATENT_HEAT_BOOST #0.25

    # Entrainment
    if in_zone and not is_inversion:
        # Cools slower at edges
        parcel_temp -= (INTERNAL_COOLING * edge_penalty)

    # Changes Lapse rate from dry to moist permanately after this point
    parcel_lapse = MOIST_LAPSE_PX if lcl_triggered else DRY_LAPSE_PX
    parcel_temp += player_vel_y * parcel_lapse

    # Mixing/dilution outside thermals
    if not in_zone:
      # Faster thermal dilution makes rising payloads stall out quicker without active heating
      parcel_temp += (env_temp - parcel_temp) * THERMAL_DILUTION_CONSTANT

    temp_diff = round(parcel_temp - env_temp, 1)

    # Buoyancy calculation
    buoyancy_acceleration = (temp_diff / env_temp) * BOUYANCY_SCALE

    # Quadratic (v^2) Atmospheric Drag
    # Fluid drag formula: F_d proportional to v^2
    quadratic_drag = QUADRATIC_DRAG_CONSTANT * (player_vel_y ** 2)
    if player_vel_y < 0:
      player_vel_y += quadratic_drag  # Fights upward motion
    elif player_vel_y > 0:
      player_vel_y -= quadratic_drag  # Fights downward motion

    if in_zone:
      if is_inversion:
        player_vel_y += INVERSION_DRAG
        player_vel_y -= buoyancy_acceleration
        if temp_diff < 0:
          player_vel_y += abs(temp_diff) * 0.15
      else:
        updraft_force = max(0.05, UPDRAFT_STRENGTH + (buoyancy_acceleration * edge_penalty * 0.8) + latent_heat_boost)
        player_vel_y -= updraft_force
      
      score += 1
      frames_without_zone = 0
    else:
      player_vel_y -= buoyancy_acceleration
      player_vel_y += GRAVITY
      frames_without_zone += 1

    if frames_without_zone > GAME_OVER_FRAMES:
      game_state = STATE_GAMEOVER

    # Caps the speed of the parcel so it doesnt shoot up way too fast, 
    # then end up in an area that is much cooler and thus infinitely rises
    if boost_timer > 0:
      boost_timer -= 1
      player_vel_y = max(BOOST_SPEED_CAP, min(MAX_DOWNWARD_VEL, player_vel_y))
    else:
      player_vel_y = max(MAX_UPWARD_VEL, min(MAX_DOWNWARD_VEL, player_vel_y))

    player_world_y += player_vel_y

    current_height = int(start_world_y - player_world_y)
    if current_height > max_height:
      max_height = current_height

    for z_dict in zones:
      z_rect = z_dict["rect"]
      if z_rect.y > camera_y + HEIGHT + 50:
        highest_y = min(zn["rect"].y for zn in zones)
        z_rect.y = highest_y - random.randint(140, 200)
        z_rect.width = random.randint(110, 160)
        z_rect.x = random.randint(15, WIDTH - z_rect.width - 15)

        sorted_zones = sorted(zones, key=lambda zn: zn["rect"].y, reverse=True)
        idx = sorted_zones.index(z_dict)
        if idx > 0 and sorted_zones[idx - 1]["type"] == "INVERSION":
          z_dict["type"] = "UNSTABLE"
        else:
          inversion_count = sum(1 for zn in zones if zn["type"] == "INVERSION")
          if inversion_count < 2 and random.random() < 0.35:
            z_dict["type"] = "INVERSION"
          else:
            z_dict["type"] = "UNSTABLE"

    for orb in orbs:
      if orb.y > camera_y + HEIGHT + 50:
        highest_orb_y = min(o.y for o in orbs)
        orb.y = highest_orb_y - random.randint(220, 420)
        orb.x = random.randint(30, WIDTH - 50)

    if screen_player_y > HEIGHT + 40:
      game_state = STATE_GAMEOVER

    # Draws screen
    for z_dict in zones:
      z_rect = z_dict["rect"]
      render_rect = pygame.Rect(
          z_rect.x, z_rect.y - camera_y, z_rect.width, z_rect.height
      )
      zone_col = (
          ZONE_INVERSION if z_dict["type"] == "INVERSION" else ZONE_UNSTABLE
      )
      pygame.draw.rect(screen, zone_col, render_rect, border_radius=6)

    for orb in orbs:
      render_orb = pygame.Rect(orb.x, orb.y - camera_y, orb.width, orb.height)
      pygame.draw.ellipse(screen, ORB_COLOR, render_orb)

    # Draws weather balloon
    balloon_center_x = int(player_x + player_width // 2)
    balloon_center_y = int(screen_player_y + 11)
    balloon_radius = 11

    pygame.draw.circle(
        screen, PLAYER_COLOR, (balloon_center_x, balloon_center_y), balloon_radius
    )

    payload_top_y = int(screen_player_y + 27)
    payload_bottom_y = int(screen_player_y + 38)
    payload_w_top = 8
    payload_w_bot = 14

    payload_points = [
        (balloon_center_x - payload_w_top // 2, payload_top_y),
        (balloon_center_x + payload_w_top // 2, payload_top_y),
        (balloon_center_x + payload_w_bot // 2, payload_bottom_y),
        (balloon_center_x - payload_w_bot // 2, payload_bottom_y),
    ]
    pygame.draw.polygon(screen, PAYLOAD_COLOR, payload_points)

    string_start_y = balloon_center_y + balloon_radius
    pygame.draw.line(
        screen,
        PAYLOAD_COLOR,
        (balloon_center_x - 3, string_start_y),
        (balloon_center_x - payload_w_top // 2, payload_top_y),
        1,
    )
    pygame.draw.line(
        screen,
        PAYLOAD_COLOR,
        (balloon_center_x + 3, string_start_y),
        (balloon_center_x + payload_w_top // 2, payload_top_y),
        1,
    )

    cloud_status = " CLOUD" if lcl_triggered else ""
    cooldown_str = " [COOLDOWN]" if burn_cooldown > 0 else ""
    hud_str = (
        f"ALT:{max_height // 10} DT:{temp_diff}C"
        f" {layer_name}{cloud_status}{cooldown_str}"
    )
    draw_text(screen, hud_str, WIDTH // 2, 25, size=15)

  # Game over screen
  elif game_state == STATE_GAMEOVER:
    draw_text(screen, "GAME OVER", WIDTH // 2, HEIGHT // 2 - 130, size=32)
    draw_text(screen, "Your parcel has reached equilibrium", WIDTH // 2, HEIGHT // 2 - 90, size=20)
    draw_text(screen, f"Final altitude: {max_height // 10} meters", WIDTH // 2, HEIGHT // 2 - 40, size=20)
    draw_text(screen, f"Total Temperature Injected: {round(temp_injected, 1)} Kelvin", WIDTH // 2, HEIGHT // 2 - 20, size=20)
    draw_text(screen, f"Spacebar Pressed: {spacebar_counter} times", WIDTH // 2, HEIGHT // 2 - 0, size=20)
    draw_button(screen, replay_btn, "REPLAY", mouse_pos)

  pygame.display.flip()
  clock.tick(60)

pygame.quit()
sys.exit()