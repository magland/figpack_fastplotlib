"""Shared command line handling for the examples.

    python examples/<example>.py                 # open with figpack's local server
    python examples/<example>.py --save out_dir  # save a static figure folder
    python examples/<example>.py --upload        # upload to figpack (needs FIGPACK_API_KEY)
"""

import argparse
import inspect


def publish(view, *, title: str, description: str = "") -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save", metavar="DIR", help="save a static figure folder")
    group.add_argument("--upload", action="store_true", help="upload to figpack")
    args = parser.parse_args()

    # store the example's source in the figure so it can be read from "Figure Info"
    caller = inspect.stack()[1].filename
    with open(caller, "r", encoding="utf-8") as f:
        script = f.read()

    if args.save:
        view.save(args.save, title=title, description=description, script=script)
        print(f"Saved to {args.save}. Serve it with: python -m http.server -d {args.save}")
    elif args.upload:
        url = view.show(
            title=title,
            description=description,
            script=script,
            upload=True,
            ephemeral=False,
            open_in_browser=False,
            wait_for_input=False,
        )
        print(f"Uploaded: {url}")
    else:
        view.show(title=title, description=description, script=script, open_in_browser=True)
