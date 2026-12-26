"""Create a Kaggle dataset with the GCS upload host rewritten to storage.googleapis.com.

On this machine www.googleapis.com is unreachable, but storage.googleapis.com works
(the same workaround as scripts/submit_alt.py uses for competition submissions).
Usage:
  python scripts/kaggle_dataset_create_alt.py <folder> [--public]
  python scripts/kaggle_dataset_create_alt.py <folder> --version "version notes"
"""
import sys
from kaggle.api.kaggle_api_extended import KaggleApi


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "kaggle_publish/dataset"
    public = "--public" in sys.argv
    version_notes = None
    if "--version" in sys.argv:
        version_notes = sys.argv[sys.argv.index("--version") + 1]

    api = KaggleApi()
    api.authenticate()
    orig = api.upload_complete

    def patched(path, url, quiet, resume=False):
        if "www.googleapis.com" in url:
            alt = url.replace("www.googleapis.com", "storage.googleapis.com")
            print("rewrite upload host:", url.split("/")[2], "->", alt.split("/")[2], flush=True)
            url = alt
        return orig(path, url, quiet, resume)

    api.upload_complete = patched
    if version_notes is not None:
        resp = api.dataset_create_version(folder, version_notes, quiet=False,
                                          convert_to_csv=False, dir_mode="skip")
    else:
        resp = api.dataset_create_new(folder, public=public, quiet=False,
                                      convert_to_csv=False, dir_mode="skip")
    print("RESP:", resp)
    print("dataset url: https://www.kaggle.com/datasets/" + str(getattr(resp, "ref", "")))


if __name__ == "__main__":
    main()
