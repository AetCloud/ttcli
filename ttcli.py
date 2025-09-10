import curses
import time
import random
import json
import os
import sys

# --- NEW: ROBUST PATHING FOR FILES ---
def get_base_path():
    """Get the base path for the application, whether running as script or frozen exe."""
    if getattr(sys, 'frozen', False):
        # We are running in a bundle
        return os.path.dirname(sys.executable)
    else:
        # We are running in a normal Python environment
        return os.path.dirname(os.path.abspath(__file__))

BASE_PATH = get_base_path()
HISTORY_FILE = os.path.join(BASE_PATH, "history.json")
WORDS_FILE = os.path.join(BASE_PATH, "words.json")

# --- DATA AND CONFIGURATION ---
MAX_HISTORY_ENTRIES = 200

try:
    with open(WORDS_FILE, "r") as f:
        WORDS = json.load(f)["words"]
except FileNotFoundError:
    print(f"Error: '{WORDS_FILE}' not found. Please ensure it's in the same directory.")
    exit()

# --- KEYBOARD AND GENERATION LOGIC ---
LEFT_HAND_CHARS = "qwertasdfgzxcvb"
RIGHT_HAND_CHARS = "yuiophjklnm"

def get_word_hand(word):
    left_count = sum(1 for char in word if char in LEFT_HAND_CHARS)
    right_count = sum(1 for char in word if char in RIGHT_HAND_CHARS)
    if not word: return 'mixed'
    if left_count / len(word) > 0.7: return 'left'
    if right_count / len(word) > 0.7: return 'right'
    return 'mixed'

def build_bigram_model(word_list):
    model = {}
    for i in range(len(word_list) - 1):
        current_word, next_word = word_list[i], word_list[i+1]
        model.setdefault(current_word, []).append(next_word)
    return model

def generate_flowing_text(model, word_list, num_words=30):
    current_word = random.choice(word_list[:50])
    text = [current_word]
    for _ in range(num_words - 1):
        current_hand = get_word_hand(current_word)
        possible_followers = model.get(current_word, [])
        roll = random.random()
        if roll < 0.8 and possible_followers:
            opposite_hand_followers = [w for w in possible_followers if get_word_hand(w) not in ('mixed', current_hand)]
            current_word = random.choice(opposite_hand_followers) if opposite_hand_followers else random.choice(possible_followers)
        elif roll < 0.95 and possible_followers:
            current_word = random.choice(possible_followers)
        else:
            current_word = random.choice(word_list[:50])
        text.append(current_word)
    return " ".join(text)

# --- DATA PERSISTENCE FUNCTIONS ---
def load_history():
    try:
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

# --- UI DISPLAY FUNCTIONS ---
def display_test(stdscr, target, current, wpm, accuracy, elapsed_time):
    h, w = stdscr.getmaxyx()
    stats_line = f"WPM: {wpm} | Accuracy: {accuracy:.2f}% | Time: {elapsed_time:.2f}s"
    stdscr.addstr(2, w // 2 - len(stats_line) // 2, stats_line)
    start_y, start_x = h // 2, w // 2 - len(target) // 2
    for i, char in enumerate(target):
        color = curses.color_pair(4)
        if i < len(current):
            color = curses.color_pair(1) if current[i] == char else curses.color_pair(2)
        try:
            stdscr.addstr(start_y, start_x + i, char, color)
        except curses.error: pass
    controls_text = "Esc - menu | Tab - restart"
    stdscr.addstr(h - 2, w // 2 - len(controls_text) // 2, controls_text, curses.color_pair(4))
    stdscr.move(start_y, start_x + len(current))

def display_results(stdscr, wpm, accuracy):
    h, w = stdscr.getmaxyx()
    result_text = f"Final WPM: {wpm} | Final Accuracy: {accuracy:.2f}%"
    stdscr.addstr(h // 2 - 1, w // 2 - len(result_text) // 2, result_text)
    controls_text = "Tab - new test | s - stats | Esc - quit"
    stdscr.addstr(h // 2 + 1, w // 2 - len(controls_text) // 2, controls_text)

def display_stats(stdscr, history):
    h, w = stdscr.getmaxyx()
    title = "--- STATS ---"
    stdscr.addstr(1, w // 2 - len(title) // 2, title)
    if history:
        avg_wpm = sum(item['wpm'] for item in history) / len(history)
        max_wpm = max(item['wpm'] for item in history)
        summary_text = f"Average WPM: {avg_wpm:.2f} | Best WPM: {max_wpm} | Tests Taken: {len(history)}"
        stdscr.addstr(3, w // 2 - len(summary_text) // 2, summary_text)
    header = f"{'Date':<22} | {'WPM':>5} | {'Accuracy':>10}"
    stdscr.addstr(5, w // 2 - len(header) // 2, header, curses.A_REVERSE)
    for i, item in enumerate(reversed(history[-10:])):
        date = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(item['timestamp']))
        line = f"{date:<22} | {item['wpm']:>5} | {item['accuracy']:>9.2f}%"
        try:
            stdscr.addstr(7 + i, w // 2 - len(header) // 2, line)
        except curses.error: break
    nav_text = "Press 'b' or 'Esc' to go back"
    stdscr.addstr(h - 2, w // 2 - len(nav_text) // 2, nav_text, curses.color_pair(4))

def display_main_menu(stdscr, menu_items, mouse_pos=None):
    h, w = stdscr.getmaxyx()
    buttons = []
    for idx, row in enumerate(menu_items):
        x = w // 2 - len(row) // 2
        y = h // 2 - len(menu_items) // 2 + idx
        button = {'text': row, 'y': y, 'x': x, 'w': len(row), 'h': 1}
        buttons.append(button)
        is_hovered = False
        if mouse_pos:
            my, mx = mouse_pos
            if y == my and x <= mx < x + len(row):
                is_hovered = True
        if is_hovered:
            stdscr.attron(curses.color_pair(4) | curses.A_REVERSE)
            stdscr.addstr(y, x, row)
            stdscr.attroff(curses.color_pair(4) | curses.A_REVERSE)
        else:
            stdscr.addstr(y, x, row)
    return buttons

# --- MAIN APPLICATION CONTROLLER ---
def main(stdscr):
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
    curses.init_pair(2, curses.COLOR_RED, curses.COLOR_BLACK)
    curses.init_pair(4, curses.COLOR_YELLOW, curses.COLOR_BLACK)
    stdscr.keypad(True)
    curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
    curses.mouseinterval(0)
    stdscr.nodelay(True)

    bigram_model = build_bigram_model(WORDS)
    history = load_history()
    
    app_state = "test"
    last_test_result = None
    mouse_pos = None
    
    target_text, current_text, start_time = "", [], None
    def reset_test():
        nonlocal target_text, current_text, start_time
        target_text = generate_flowing_text(bigram_model, WORDS)
        current_text = []
        start_time = None
        
    reset_test()

    while True:
        try:
            key = stdscr.getkey()
        except:
            key = None

        if key == "KEY_MOUSE":
            try:
                _, mx, my, _, _ = curses.getmouse()
                mouse_pos = (my, mx)
            except curses.error:
                mouse_pos = None
        else:
            mouse_pos = None
        
        if key == '\t':
            reset_test()
            app_state = "test"
            continue

        stdscr.erase()

        if app_state == "test":
            curses.curs_set(1)
            if key:
                if start_time is None and len(key) == 1 and not key.isspace():
                    start_time = time.time()
                if key in ("KEY_BACKSPACE", '\b', '\x7f'):
                    if current_text: current_text.pop()
                elif len(key) == 1 and ord(key) == 27:
                    app_state = "main_menu"
                elif len(key) == 1:
                    current_text.append(key)
            
            elapsed_time = max(time.time() - start_time, 1) if start_time else 0
            correct_chars = sum(1 for i, c in enumerate("".join(current_text)) if i < len(target_text) and c == target_text[i])
            wpm = int((correct_chars / 5) / (elapsed_time / 60)) if elapsed_time > 0 else 0
            accuracy = (correct_chars / len(current_text)) * 100 if current_text else 0
            display_test(stdscr, target_text, "".join(current_text), wpm, accuracy, elapsed_time)

            if "".join(current_text) == target_text:
                last_test_result = {'wpm': wpm, 'accuracy': accuracy, 'timestamp': time.time()}
                history.append(last_test_result)
                history = history[-MAX_HISTORY_ENTRIES:]
                save_history(history)
                app_state = "results"
        
        elif app_state == "results":
            curses.curs_set(0)
            if last_test_result:
                display_results(stdscr, last_test_result['wpm'], last_test_result['accuracy'])
            if key == 's': app_state = "stats"
            elif key and len(key) == 1 and ord(key) == 27: return

        elif app_state == "stats":
            curses.curs_set(0)
            display_stats(stdscr, history)
            if key and (key == 'b' or (len(key) == 1 and ord(key) == 27)):
                app_state = "results"

        elif app_state == "main_menu":
            curses.curs_set(0)
            menu_items = ["Resume", "Stats", "Quit"]
            buttons = display_main_menu(stdscr, menu_items, mouse_pos)
            
            if mouse_pos:
                my, mx = mouse_pos
                for button in buttons:
                    if button['y'] == my and button['x'] <= mx < button['x'] + button['w']:
                        if button['text'] == 'Resume': app_state = 'test'
                        elif button['text'] == 'Stats': app_state = 'stats_from_menu'
                        elif button['text'] == 'Quit': return
                        mouse_pos = None

            if key and len(key) == 1 and ord(key) == 27:
                app_state = "test"
        
        elif app_state == "stats_from_menu":
            curses.curs_set(0)
            display_stats(stdscr, history)
            if key and (key == 'b' or (len(key) == 1 and ord(key) == 27)):
                app_state = "main_menu"

        stdscr.refresh()
        time.sleep(0.01)

if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except SystemExit:
        pass
    finally:
        print("Thanks for playing!")