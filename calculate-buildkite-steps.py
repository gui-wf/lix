import subprocess
import itertools
import json
import typing
import graphlib
import textwrap
import sys
import logging
import json

logging.basicConfig(format="[%(asctime)s] %(message)s", level=logging.INFO)
log = logging.getLogger(__name__)

SYSTEMS = {
    'x86_64-linux',
    'aarch64-linux',
    'aarch64-darwin',

    # disabled due to low utility
    # 'i686-linux',

    # disabled due to low capacity
    # 'x86_64-darwin',
}
EVAL_WORKERS = 4
EVAL_MEMORY = 4096

class Job(typing.NamedTuple):
    drv: str
    name: str
    system: str
    path: list[str]
    expensive: bool

    def __hash__(self):
        return hash(self.drv)
    def __eq__(self, other):
        return self.drv == other.drv

    def group(self):
        return self.path[0]
    def drv_hash(self):
        return self.drv.rpartition("/")[2].partition("-")[0]

class EvalFailure(Exception):
    errors: list[str]

    def __init__(self, errors):
        self.errors = errors

def get_jobs() -> list[Job]:
    nej = subprocess.Popen(
        ["nix-eval-jobs",
         "--flake", ".#hydraJobs",
         "--option", "eval-cache", "false",
         "--meta",
         "--quiet",
         "--workers", str(EVAL_WORKERS),
         "--max-memory-size", str(EVAL_MEMORY),
         "--show-trace",
         "--force-recurse",
        ],
        stdout=subprocess.PIPE
    )
    drvs = []
    errors = []
    while line := nej.stdout.readline():
        item = json.loads(line)
        log.info("found %s", item['attr'])
        if 'error' in item:
            errors.append(item)
        elif item['system'] in SYSTEMS:
            drvs.append(item)

    if nej.wait(60) != 0:
        raise subprocess.CalledProcessError(nej.returncode, nej.args)
    elif errors:
        raise EvalFailure(errors)

    return [
        # we use "has a mainProgram" as the marker for expensive builds.
        # at time of writing this matches only lix builds, not n-e-j etc
        Job(drv=j['drvPath'], name=j['attr'], system=j['system'], path=j['attrPath'],
            expensive=j.get('meta', {}).get('mainProgram'))
        for j in drvs
    ]

def get_dependencies(jobs: list[Job]) -> dict[Job, set[Job]]:
    log.info("getting derivation infos")
    by_drv = { j.drv: j for j in jobs }
    drv_info = json.loads(subprocess.run(
        ["nix", "derivation", "show", "-r", *by_drv.keys()],
        capture_output=True,
        check=True
    ).stdout.decode())
    log.info("calculating dependencies")
    deps = { drv: set(info["inputDrvs"].keys()) for drv, info in drv_info.items() }
    for n in graphlib.TopologicalSorter(deps).static_order():
        for d in tuple(deps[n]):
            deps[n].update(deps[d])
    return { j: set(( by_drv[d] for d in deps[j.drv] & by_drv.keys() )) for j in jobs }

try:
    # make unique based on drv hash to avoid errors when multiple attrs
    # point to the same derivations. sort by attrpath for stable order.
    jobs = [
        tuple(js[1])[0]
        for all_jobs in [ get_jobs() ]
        for sorted_jobs in [ sorted(all_jobs, key=lambda j: (j.drv, j.path)) ]
        for js in itertools.groupby(sorted_jobs, lambda j: j.drv)
    ]
    deps = get_dependencies(jobs)

    commands = [
        {
            'group': group,
            'steps': [
                {
                    'command': textwrap.dedent(f'''
                        set -ueo pipefail
                        resultPath=$(nix build --print-out-paths --no-link -L ".#hydraJobs.{job.name}^*")
                        echo "Built paths: $$resultPath"
                        attic push afnix-ci $$resultPath || true
                    '''),
                    'label': ".".join(job.path),
                    'key': job.drv_hash(),
                    'depends_on': [ d.drv_hash() for d in deps[job] ],
                    'agents': {
                        'queue': job.system,
                        ('large' if job.expensive else 'small'): True,
                    },
                }
                for job in items
            ],
        }
        for group, items in itertools.groupby(sorted(jobs, key=Job.group), Job.group)
    ] + [
        {
            'wait': '~',
            'continue_on_failure': True,
        },
        {
            # Exit with success or failure depending on whether any other steps
            # failed (but not retried).
            #
            # This information is checked by querying the Buildkite REST API
            # and counting all non-`passed` steps.
            #
            # This step must be :ice_cream: (yes, really!) because the post-command
            # hook will inspect this name.
            #
            # Note that this step has requirements for the agent environment:
            #
            #  * curl and jq must be on the $PATH of build agents (enforced via nixos config)
            #  * a buildkite secret named `build_status_token` with `read_builds` access must exist
            'label': ':ice_cream:',
            'command': textwrap.dedent("""
                set -ueo pipefail

                readonly FAILED_JOBS=$(curl --silent \
                    -H "Authorization: Bearer $(buildkite-agent secret get build_status_token)" \
                    "https://api.buildkite.com/v2/organizations/$${BUILDKITE_ORGANIZATION_SLUG}/pipelines/$${BUILDKITE_PIPELINE_SLUG}/builds/$${BUILDKITE_BUILD_NUMBER}" \
                    | jq '.jobs | map(select(has("state") and .state != "passed" and .name != ":ice_cream:")) | length')

                echo "$$FAILED_JOBS build jobs failed."
                (( $$FAILED_JOBS == 0 ))
            """),
        }
    ]

    print(json.dumps({'steps': commands}, indent=2))
except EvalFailure as e:
    print("")
    print("\x1b[1m\x1b[31mERRORS\x1b[0m encountered during evaluation:")
    for e in e.errors:
        print(f"\ton attribute hydraJobs.\x1b[1m{e['attr']}\x1b[0m:")
        print(textwrap.indent(e['error'], "\t\t"))
    sys.exit(1)
