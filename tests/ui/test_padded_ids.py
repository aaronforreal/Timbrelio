from timbrelio.ui.data import read_coordinates
from timbrelio.ui.neighbours import index_neighbours, neighbours_for_seed, read_neighbours


def test_saved_fma_ids_survive_both_csv_readers(tmp_path):
    coordinates = tmp_path / "coordinates.csv"
    coordinates.write_text("track_id,x,y,title\n000001,0,0,Seed\n000002,1,1,Neighbour\n")
    saved = tmp_path / "neighbours.csv"
    saved.write_text("seed_track_id,representation,neighbour_track_id,rank,distance\n"
                     "000001,OpenL3,000002,1,0.2\n")
    tracks = read_coordinates(coordinates)
    rows = neighbours_for_seed(index_neighbours(read_neighbours(saved)), tracks,
                               seed_track_id="000001", representation="OpenL3")
    assert list(tracks.track_id) == ["000001", "000002"]
    assert [(r.track_id, r.title, r.on_map) for r in rows] == [("000002", "Neighbour", True)]
