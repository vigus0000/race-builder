"""Player, part, car and car version endpoints."""

from dataclasses import asdict

from fastapi import APIRouter

from app.api.deps import Connection, CurrentPlayer, OwnedCar
from app.db.repositories import car_versions, cars, parts_catalog, players
from app.schemas.api import Car, CarCreate, CarVersion, Part, Player, PlayerCreate
from app.schemas.car import CarSpec

router = APIRouter(prefix="/api")


def _version(row: car_versions.CarVersionRow) -> CarVersion:
    return CarVersion(
        id=row.id,
        car_id=row.car_id,
        version=row.version,
        spec_hash=row.spec_hash,
        spec=row.spec,
    )


@router.post("/players", status_code=201)
def create_player(body: PlayerCreate, conn: Connection) -> Player:
    return Player(**asdict(players.create(conn, body.name)))


@router.get("/parts")
def list_parts(conn: Connection) -> list[Part]:
    return [Part(**asdict(row)) for row in parts_catalog.list_all(conn)]


@router.post("/cars", status_code=201)
def create_car(body: CarCreate, player: CurrentPlayer, conn: Connection) -> Car:
    row = cars.create(conn, player.id, body.name)
    return Car(id=row.id, name=row.name)


@router.get("/cars")
def list_cars(player: CurrentPlayer, conn: Connection) -> list[Car]:
    return [Car(id=r.id, name=r.name) for r in cars.list_by_player(conn, player.id)]


@router.post("/cars/{car_id}/versions", status_code=201)
def create_car_version(spec: CarSpec, car: OwnedCar, conn: Connection) -> CarVersion:
    return _version(car_versions.create(conn, car.id, spec))


@router.get("/cars/{car_id}/versions")
def list_car_versions(car: OwnedCar, conn: Connection) -> list[CarVersion]:
    return [_version(row) for row in car_versions.list_by_car(conn, car.id)]
