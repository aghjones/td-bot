# nfl-bot

[![CI](https://github.com/aghjones/nfl-bot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aghjones/nfl-bot/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/aghjones/nfl-bot/badges/coverage.json)](https://github.com/aghjones/nfl-bot/actions/workflows/ci.yml)

A Twitter and Bluesky bot that posts a highlight of every NFL touchdown. Based on
[goal-bot](https://github.com/aghjones/goal-bot), the NHL goal bot.

## How it works

1. Each morning (7 AM Eastern) the bot reads the day's games from ESPN's public NFL API
   (`site.api.espn.com/.../scoreboard`) and starts a thread per game at kickoff.
2. Every 15 seconds each thread reads the game summary (`.../summary?event={id}`). Its
   `scoringPlays` list gives each touchdown's play text (who threw, ran, caught or returned it),
   quarter, clock and score.
3. For each touchdown the bot finds its highlight clip on the game's public NFL.com page
   (`nfl.com/games/{away}-at-{home}-{season}-{reg|post|pre}-{week}`, see `src/video/nfl.py`). The
   page embeds the game's clips, and each clip's `playIds` are the same play numbers that end
   ESPN's scoring play IDs, so the touchdown is matched to its clip exactly.
4. Once a clip is found it is downloaded from its NFL.com page by yt-dlp, which handles
   NFL.com's authentication itself, and posted to Bluesky and Twitter:

   ```
   Chicago touchdown!

   Case Keenum throws an 8-yard TD pass to Luther Burden III with 8:47 left in the 1st quarter.

   PHI: 0 | CHI: 7

   #PHIvsCHI #FlyEaglesFly #DaBears
   ```

   The score is ESPN's score for the play, which includes the extra point or two-point
   conversion once it has been attempted. The score line also identifies the post when checking
   for duplicates after a restart.

Touchdowns without a matching clip are not posted unless `POST_WITHOUT_VIDEO_AFTER_MINUTES` is
set, in which case they are posted as text after that delay. Games are watched for
`POST_GAME_PARSE_MINUTES` (default 180) after they end, since clips are often uploaded late.

yt-dlp's NFL.com support relies on credentials that NFL.com rotates, and yt-dlp releases carry
the current ones. The bot upgrades yt-dlp at startup and every morning (`YTDLP_AUTO_UPDATE`), and
runs it as a separate process so the upgrade takes effect without a restart.

## Configuration

Copy `.env.example` to `config/.env` and fill in the Bluesky and Twitter credentials for the bot
accounts. See `.env.example` for the optional settings.

## How to dry run against a past day's games

```shell
> python main.py --dry-run --date 2026-10-01
```

## How to run unit tests

```shell
> make test
```

## How to get test coverage report

```shell
> make coverage
```

This fails if coverage is below the minimum set in `.coveragerc`. CI runs the same check.

## How to lint source files

```shell
> make lint
```

## How to perform static analysis

```shell
> make analyze
```

## How to build and run the docker container

```shell
> make run
```

## How to smoke test the production image

```shell
> make docker-test
```

## Status pages

| Page | Shows | Who can see it |
|---|---|---|
| `/health` | Whether commands are being processed | Everyone |
| `/up` | Whether there is a problem, without details | Everyone |
| `/status` | Checks, last posts and recent errors, as JSON | Only with `DASHBOARD_TOKEN` |
| `/logs` | The log. Add `?previous=1` for the one before it | Only with `DASHBOARD_TOKEN` |

Send the token in an `Authorization: Bearer <token>` header. If `DASHBOARD_TOKEN` is not set,
nobody can open the last two.

## Deploying

Pushing to `main` runs the checks and pushes an image to GitHub's container registry. If the
repository variable `DEPLOY_TARGET` is `lightsail`, it then updates the image of the Lightsail
container service `nfl-bot` in `ca-central-1`. All other settings are copied from the deployment
that is already running, so credentials are only kept in Lightsail.

To set it up:

1. Make the `nfl-bot` package public in GitHub, so that Lightsail can download the image.
2. Create the container service and make its first deployment by hand, with port 5000 open and the
   settings from `.env.example`. Also set `HEALTH_WATCHDOG_ENABLED=true` and
   `START_DELAY_SECONDS=120`, since Lightsail runs the old and new copies together for a while.
3. Add the repository secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. The key needs
   `lightsail:GetContainerServices` and `lightsail:CreateContainerServiceDeployment`.
4. Set the repository variable `DEPLOY_TARGET` to `lightsail`.

Only run one copy of the bot at a time, or both will post every touchdown. Stop any other copy
before the first deployment.
