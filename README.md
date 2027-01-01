# td-bot

[![CI](https://github.com/aghjones/td-bot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aghjones/td-bot/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/aghjones/td-bot/badges/coverage.json)](https://github.com/aghjones/td-bot/actions/workflows/ci.yml)

A Twitter and Bluesky bot that posts highlights when touchdowns are scored in the NFL.

See the bot in action: [@nfltds.aghj.io](https://bsky.app/profile/did:plc:bwfk5n67yg3siyjcbrfa4ocf)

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

## How to build the docker container

```shell
> make build
```

## How to deploy the docker container

Push to `main`. Once the checks pass, CI deploys it to AWS Lightsail.
