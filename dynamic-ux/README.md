# Building
corepack enable
yarn install
yarn build

# Running live-app-server
In separate terminals run:
1. `yarn workspace live-app-server dev`
2. `cd packages/live-app-server && python websocket_server.py`
3. Whatever is needed to send code to the websocket server, e.g. `python playwright_runner.py`.

## License

See [LICENSE](LICENSE) for details.
