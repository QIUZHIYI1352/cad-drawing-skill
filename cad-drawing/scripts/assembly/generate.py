"""Backward compatible entry point. Route every build through the review gate."""
if __name__ == '__main__':
    import runpy
    from pathlib import Path
    runpy.run_path(str(Path(__file__).with_name('build.py')),run_name='__main__')
