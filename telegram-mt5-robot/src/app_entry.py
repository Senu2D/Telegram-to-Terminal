from __future__ import annotations

import argparse
import sys


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Telegram MT5 Robot application entrypoint')
    parser.add_argument('--role', choices=['desktop', 'router', 'dashboard', 'autostart'], default='desktop')
    parser.add_argument('--action', choices=['enable', 'disable', 'status'], help='Only used with --role autostart')
    parser.add_argument('--host', default='127.0.0.1', help='Only used with --role dashboard')
    parser.add_argument('--port', type=int, default=8787, help='Only used with --role dashboard')
    parser.add_argument('--exe', default=None, help='Only used with --role autostart')
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.role == 'desktop':
        from desktop_app import main as desktop_main
        desktop_main()
        return

    if args.role == 'router':
        from run_signal_router import main as router_main
        import asyncio
        try:
            asyncio.run(router_main())
        except KeyboardInterrupt:
            pass
        return

    if args.role == 'dashboard':
        from dashboard_server import make_dashboard_app
        from daily_report import load_database_path
        from wsgiref.simple_server import make_server

        database_path = load_database_path()
        app = make_dashboard_app(database_path)
        with make_server(args.host, args.port, app) as server:
            server.serve_forever()
        return

    if args.role == 'autostart':
        if not args.action:
            raise SystemExit('--action is required when --role autostart is used.')
        from configure_autostart import main as autostart_main
        sys.argv = [sys.argv[0], args.action] + ([f'--exe={args.exe}'] if args.exe else [])
        autostart_main()
        return


if __name__ == '__main__':
    main()
