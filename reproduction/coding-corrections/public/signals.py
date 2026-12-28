"""Recognisable validation commands and test summaries. Strings are inert data."""

import re

COMMAND = re.compile(
    r"""(?:^|[\n;&|])[ \t]*(?:(?:[A-Za-z_][a-zA-Z_0-9]*=[^\s;|&]+|env|sudo|time|timeout[ \t]+\d+[smh]?|uv[ \t]+run|poetry[ \t]+run|npx|nova|--compact|run[ \t]+--)[ \t]+){0,8}(?:[./A-Za-z0-9_-]+/)?(?:(?:python(?:3(?:\.\d+)?)?[ \t]+-m[ \t]+)?(?:pytest|unittest|mypy|compileall|ruff)|py\.test|tox|jest|eslint|tsc|vitest|mocha|xcodebuild|pyright|mvnw?|gradlew?|sbt|rebar3[ \t]+(?:eunit|ct|compile)|cabal[ \t]+(?:test|build)|stack[ \t]+(?:test|build)|dart[ \t]+(?:test|analyze|compile)|flutter[ \t]+(?:test|analyze|build)|lein[ \t]+test|make|gmake|cmake[ \t]+--build|(?:cargo(?:[ \t]+\+[-.\w]+)?|go|npm|pnpm|yarn|bun|swift|dotnet|mix|bazel|zig|deno|just)[ \t]+(?:run[ \t]+)?(?:test|build|check|verify|typecheck|lint|nextest|vet|clippy|test:unit|test:ci|tests))(?=[\s|&;]|$)"""
)
# Deliberately explicit report shapes. A failed assertion in source text is insufficient.
RED = re.compile(r"""(?mix)
^[ \t=]*[1-9]\d*[ ]failed(?:[, ]|$)
|^FAILED[ ]\S+::\S+
|^FAILED[ ]\((?:failures|errors)=[1-9]\d*
|^---[ ]FAIL:[ ]\S+
|^FAIL[ \t]+\S+[ \t]+\d+(?:\.\d+)?s
|^test[ ]result:[ ]FAILED\.
|^error\[[A-Z]\d+\]:
|^error:[ ]could[ ]not[ ]compile[ ]
|^.*?\(\d+,\d+\):[ ]error[ ](?:TS|FS|CS)[0-9]+:
|^[ \t]*(?:Test[ ]Suites?|Tests?):[ \t]*[1-9]\d*[ ]failed
|^[ \t]*(?:✖|×)[ \t]+[1-9]\d*[ ](?:test|error)
|^[ \t]*\[[A-Z]+\][ ]BUILD[ ]FAILURE
|^Build[ ]FAILED[. \t]*$
|^FAILED![ \t]+-[ \t]+Failed:[ \t]*[1-9]\d*,
|^Executed[ ]\d+[ ]tests?,[ ]with[ ][1-9]\d*[ ]failures?\b
|^(?:\d+[ ]\w+,[ ]){0,3}\d+[ ]tests?,[ ](?:\d+[ ]\w+,[ ]){0,2}[1-9]\d*[ ]failures?\b
|^BUILD[ ]FAILED\b
""")
GREEN = re.compile(r"""(?mix)
^[ \t=]*[1-9]\d*[ ]passed(?:[, ]|$)
|^OK(?:[ ]\((?:skipped|expected[ ]failures)=\d+\))?[ \t]*$
|^ok[ \t]+\S+[ \t]+(?:\d+(?:\.\d+)?s|\(cached\))
|^test[ ]result:[ ]ok\.[ ][1-9]\d*[ ]passed
|^[ \t]*(?:Test[ ]Suites?|Tests?):[ \t]*[1-9]\d*[ ]passed
|^[ \t]*\[[A-Z]+\][ ]BUILD[ ]SUCCESS\b
|^Passed![ \t]+-[ \t]+Failed:[ \t]*0,[ \t]+Passed:[ \t]*[1-9]\d*,
|^Executed[ ][1-9]\d*[ ]tests?,[ ]with[ ]0[ ]failures?\b
|^(?:\d+[ ]\w+,[ ]){0,3}[1-9]\d*[ ]tests?,[ ]0[ ]failures?(?:[, ]|$)
|^BUILD[ ]SUCCESSFUL\b
""")
COLOUR = re.compile(r"\x1b\[[0-9;]*[mK]")


def flags(text):
    text = COLOUR.sub("", text[:262144])
    return bool(RED.search(text)), bool(GREEN.search(text))


def check(text):
    return bool(COMMAND.search(text[:131072]))
