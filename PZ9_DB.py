import psycopg2

class SQLTable:
    def __init__(self, db_config, table_name):
        self.db_config = db_config
        self.table_name = table_name
        self.connection = psycopg2.connect(**db_config)
        self.cursor = self.connection.cursor()

    def _build_where_clause(self, filters, table_name=None):
        if not filters:
            return "", []

        prefix = f"{table_name}." if table_name else ""
        conditions = []
        values = []

        for key, value in filters.items():
            if isinstance(value, str) and '%' in value:
                conditions.append(f"{prefix}{key} LIKE %s")
            else:
                conditions.append(f"{prefix}{key} = %s")
            values.append(value)

        where_str = " WHERE " + " AND ".join(conditions)
        return where_str, values

    # CREATE
    def create_table(self, columns):
        cols = ', '.join(f"{name} {dtype}" for name, dtype in columns.items())
        query = f"CREATE TABLE IF NOT EXISTS {self.table_name} ({cols})"
        self.cursor.execute(query)
        self.connection.commit()
        print(f"Таблица '{self.table_name}' готова.")

    # INSERT
    def insert(self, data):
        columns = ', '.join(data.keys())
        placeholders = ', '.join(['%s'] * len(data))
        query = f"INSERT INTO {self.table_name} ({columns}) VALUES ({placeholders}) RETURNING *"
        self.cursor.execute(query, tuple(data.values()))
        self.connection.commit()
        return self.cursor.fetchone()

    # READ (с фильтрацией)
    def select_all(self, filters=None):
        where_clause, values = self._build_where_clause(filters)
        query = f"SELECT * FROM {self.table_name}{where_clause}"
        self.cursor.execute(query, values)
        return self.cursor.fetchall()

    # UPDATE (с фильтрацией)
    def update(self, data, filters):
        set_clause = ", ".join([f"{k} = %s" for k in data.keys()])
        where_clause, where_values = self._build_where_clause(filters)

        if not filters:
            print("Предупреждение: попытка обновления без фильтров отклонена для безопасности.")
            return 0

        query = f"UPDATE {self.table_name} SET {set_clause}{where_clause}"
        self.cursor.execute(query, list(data.values()) + where_values)
        self.connection.commit()
        return self.cursor.rowcount

    # DELETE (с фильтрацией)
    def delete(self, filters):
        where_clause, values = self._build_where_clause(filters)
        if not filters:
            print("Предупреждение: удаление без фильтров невозможно.")
            return 0

        query = f"DELETE FROM {self.table_name}{where_clause}"
        self.cursor.execute(query, values)
        self.connection.commit()
        return self.cursor.rowcount

    # СЛОЖНЫЕ ЗАПРОСЫ (JOIN и UNION)
    def join(self, other_table, left_on, right_on, join_type="INNER", filters=None):
        where_clause, values = self._build_where_clause(filters, table_name=self.table_name)

        query = f"""
               SELECT * FROM {self.table_name}
               {join_type} JOIN {other_table} 
               ON {self.table_name}.{left_on} = {other_table}.{right_on}
               {where_clause}
           """
        self.cursor.execute(query, values)
        return self.cursor.fetchall()


    def union(self, other_table, columns="*", filters=None):
        where_clause, values = self._build_where_clause(filters)
        query = f"""
            SELECT {columns} FROM {self.table_name} {where_clause}
            UNION
            SELECT {columns} FROM {other_table} {where_clause}
        """
        self.cursor.execute(query, values + values)
        return self.cursor.fetchall()

    def close(self):
        self.cursor.close()
        self.connection.close()

if __name__ == "__main__":
    db_config = {
        'host': 'localhost',
        'port': 5432,
        'user': 'admin',
        'password': 'password',
        'database': 'postgres'
    }

    try:
        clients = SQLTable(db_config, 'clients')
        trainers = SQLTable(db_config, 'trainers')
        payments = SQLTable(db_config, 'payments')

        print("INSERT: Добавление группы тестовых клиентов")
        clients.insert({'first_name': 'Daria', 'last_name': 'Kravz', 'phone': '333', 'email': 'daria@fit.ru'})
        print("Клиенты добавлены.")

        print("\nSELECT с фильтром: Ищем всех Беловых")
        belovs = clients.select_all(filters={'last_name': 'Belov%'})
        for row in belovs:
            print(f" Найдено: {row[1]} {row[2]} (Email: {row[4]})")

        print(f"Запросы JOIN")
        inner_res = payments.join('clients', 'id_client', 'id_client')
        print(f"Клиенты с оплатами: {len(inner_res)}")
        left_res = clients.join('payments', 'id_client', 'id_client', join_type='LEFT')
        print(f"Всего клиентов в отчете: {len(left_res)}")
        full_res = clients.join('payments', 'id_client', 'id_client', join_type='FULL')
        print(f"Результат FULL JOIN (все связи): {len(full_res)}")
        right_res = payments.join('clients', 'id_client', 'id_client', join_type='RIGHT')
        print(f"Результат RIGHT JOIN (все клиенты): {len(right_res)}")
        print("\nUNION: Сбор всех контактов (клиенты + тренеры)")
        all_emails = clients.union('trainers', columns='email')
        print(f" Всего уникальных почтовых адресов в системе: {len(all_emails)}")

        print("\nUPDATE: Изменение данных по фильтру")
        updated_count = clients.update(
            data={'email': 'anna_new@fit.ru'},
            filters={'first_name': 'Anna', 'last_name': 'Belova'}
        )
        print(f" Обновлено строк: {updated_count}")

        print("\nDELETE: Удаление тестовой записи")
        deleted_count = clients.delete(filters={'last_name': 'Kravz'})
        print(f" Удалено записей: {deleted_count}")

    except Exception as e:
        print(f" Ошибка при выполнении: {e}")
    finally:
        clients.close()
        trainers.close()
        payments.close()