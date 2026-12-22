"""PyInstaller script entrypoint; package-relative resource paths remain intact."""

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    from app.main import main
    raise SystemExit(main())
