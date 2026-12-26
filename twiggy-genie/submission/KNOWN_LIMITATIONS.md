# Known Limitations & Honest Disclosures

1. **Simulated Data**: Inventory quantities (`dish_inventory`), delivery ETAs, rider locations (`delivery_partners`), and order tracking lifecycle are simulated — Twiggy Genie does **not** connect to live restaurant POS systems or GPS delivery networks.
2. **Docker Runtime Verification (`BLOCKED`)**: Docker CLI `28.5.1` is installed, and `backend/Dockerfile`, `frontend/Dockerfile`, `backend/entrypoint.py`, and `docker-compose.yml` passed static inspection, but `com.docker.service` is `Stopped` (`Manual`) in this environment, so live container builds/smoke tests were not executed.
3. **MCP Inspector**: `npx @modelcontextprotocol/inspector` was not run interactively; protocol compatibility was verified via standalone pure-HTTP external client processes against live `uvicorn`.
4. **Video Recording**: Only the recording storyboard (`VIDEO_STORYBOARD.md`) has been prepared; the video has **not** yet been recorded.
5. **SQLite Scaling**: SQLite with WAL + `busy_timeout=5000` is suited for single-node competition demos; multi-replica production deployments should migrate `DATABASE_URL` to PostgreSQL.
6. **MCP Error Shape**: Tool business-rule rejections return `{"error": "..."}` inside `content[0].text` with `isError: false`.
