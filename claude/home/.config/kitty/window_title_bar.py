# Pane title bars (shown when a tab is split). The drawing lives in tab_bar.py.
from kitty.tab_bar import load_custom_draw_tab_module

draw_window_title = load_custom_draw_tab_module()['draw_window_title']
