# Open a second window, with its own tabs, beside this one: kitten split.py right|down
from kittens.tui.handler import result_handler


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    from kitty.tabs import TabManager
    TabManager.kitty_tabs_split(down=args[1:] == ['down'])
