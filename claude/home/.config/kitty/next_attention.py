# Jump to the pane that needs you most: waiting for an answer, then failed, then finished.
from kittens.tui.handler import result_handler

ORDER = {'blocked': 3, 'error': 2, 'done': 1}


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    def urgency(w):
        r = w.program_status.most_urgent()
        return ORDER.get(r.state.name, 0) if r else 0

    waiting = [w for w in boss.window_id_map.values() if urgency(w) and w.id != target_window_id]
    if waiting:
        boss.set_active_window(max(waiting, key=urgency), switch_os_window_if_needed=True)
