def test_db_check_acepta_solo_los_indices_redundantes_heredados(app, db):
    cli = app.test_cli_runner()

    try:
        stamp = cli.invoke(args=["db", "stamp", "head"])
        assert stamp.exit_code == 0, stamp.output

        sin_redundantes = cli.invoke(args=["db", "check"])
        assert sin_redundantes.exit_code == 0, sin_redundantes.output

        with app.app_context(), db.engine.begin() as connection:
            connection.exec_driver_sql("CREATE INDEX usuario_id ON favoritos (usuario_id)")
            connection.exec_driver_sql("CREATE INDEX follower_id ON seguidores (follower_id)")

        con_redundantes = cli.invoke(args=["db", "check"])
        assert con_redundantes.exit_code == 0, con_redundantes.output

        with app.app_context(), db.engine.begin() as connection:
            connection.exec_driver_sql("DROP INDEX clase_id")

        sin_indice_necesario = cli.invoke(args=["db", "check"])
        assert sin_indice_necesario.exit_code != 0
        assert "add_index" in sin_indice_necesario.output
        assert "'clase_id'" in sin_indice_necesario.output
    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
