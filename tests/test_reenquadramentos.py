from linguabit.data_files import load_reframe_catalog


def test_catalog_has_at_least_30_pairs() -> None:
    assert len(load_reframe_catalog()) >= 30


def test_catalog_ids_are_unique() -> None:
    ids = [item.id for item in load_reframe_catalog()]
    assert len(ids) == len(set(ids))


def test_forbidden_examples_differ_from_accepted() -> None:
    for item in load_reframe_catalog():
        assert not set(item.exemplos_aceitos) & set(item.exemplos_que_nao_valem), item.id
