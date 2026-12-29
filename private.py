"""Launch a restricted research site behind a TLS reverse proxy."""

from app import serve

if __name__ == "__main__":
    serve(hosted=True)
