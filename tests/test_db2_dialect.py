# -------------------------------------------------------------------------------------------------#
#                      DISCLAIMER OF WARRANTIES AND LIMITATION OF LIABILITY                       #
#                                                                                                 #
#  (C) COPYRIGHT International Business Machines Corp. 2026 All Rights Reserved                  #
#  Licensed Materials - Property of IBM                                                           #
#                                                                                                 #
#  US Government Users Restricted Rights - Use, duplication or disclosure restricted by GSA ADP   #
#  Schedule Contract with IBM Corp.                                                               #
#                                                                                                 #
#  The following source code ("Sample") is owned by International Business Machines Corporation   #
#  or one of its subsidiaries ("IBM") and is copyrighted and licensed, not sold. You may use,    #
#  copy, modify, and distribute the Sample in any form without payment to IBM, for the purpose    #
#  of assisting you in the creation of Python applications using the ibm_db library.              #
#                                                                                                 #
#  The Sample code is provided to you on an "AS IS" basis, without warranty of any kind. IBM     #
#  HEREBY EXPRESSLY DISCLAIMS ALL WARRANTIES, EITHER EXPRESS OR IMPLIED, INCLUDING, BUT NOT       #
#  LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE.    #
#  Some jurisdictions do not allow for the exclusion or limitation of implied warranties, so the  #
#  above limitations or exclusions may not apply to you. IBM shall not be liable for any damages  #
#  you suffer as a result of using, copying, modifying or distributing the Sample, even if IBM    #
#  has been advised of the possibility of such damages.                                           #
# -------------------------------------------------------------------------------------------------#

"""
Tests for Db2 SQLGlot dialect plugin.

This test suite validates the Db2 dialect implementation including:
- Basic SQL parsing and generation
- Type conversions (BOOLEAN, NCHAR, NVARCHAR)
- Db2-specific functions (POSSTR, DAYOFWEEK, VARCHAR_FORMAT)
- FETCH FIRST and OFFSET syntax
- NULL ordering and typed division
"""

import unittest

from sqlglot import ErrorLevel, __version_tuple__, exp, parse_one

# Import the dialect to ensure it's registered
from db2_sqlglot import Db2  # noqa: F401


class Validator(unittest.TestCase):
    """Base test validator with helper methods."""

    dialect = "db2"

    def parse_one(self, sql, **kwargs):
        return parse_one(sql, read=self.dialect, **kwargs)

    def validate_identity(self, sql, write_sql=None, pretty=False, identify=False):
        """Validate that SQL round-trips correctly."""
        expression = self.parse_one(sql)
        self.assertEqual(
            write_sql or sql,
            expression.sql(dialect=self.dialect, pretty=pretty, identify=identify),
        )
        return expression

    def validate_all(self, sql, read=None, write=None, pretty=False, identify=False):
        """
        Validate that:
        1. Everything in `read` transpiles to `sql`
        2. `sql` transpiles to everything in `write`
        """
        expression = self.parse_one(sql)

        for read_dialect, read_sql in (read or {}).items():
            with self.subTest(f"{read_dialect} -> {sql}"):
                self.assertEqual(
                    parse_one(read_sql, read_dialect).sql(
                        self.dialect,
                        unsupported_level=ErrorLevel.IGNORE,
                        pretty=pretty,
                        identify=identify,
                    ),
                    sql,
                )

        for write_dialect, write_sql in (write or {}).items():
            with self.subTest(f"{sql} -> {write_dialect}"):
                self.assertEqual(
                    expression.sql(
                        write_dialect,
                        unsupported_level=ErrorLevel.IGNORE,
                        pretty=pretty,
                        identify=identify,
                    ),
                    write_sql,
                )


class TestDb2(Validator):
    """Test suite for Db2 dialect."""

    dialect = "db2"

    def test_db2(self):
        # Test basic identity
        self.validate_identity("SELECT * FROM table1")
        self.validate_identity("SELECT a, b, c FROM table1")
        # Note: SQLGlot 30.x normalizes INT to INTEGER
        # (both are valid Db2 synonyms)
        self.validate_identity("CREATE TABLE t (a SMALLINT, b INTEGER, c BIGINT)")
        self.validate_identity("CREATE TABLE t (a CHAR(10), b VARCHAR(100))")
        self.validate_identity("CREATE TABLE t (a DECIMAL(10, 2))")
        self.validate_identity("CREATE TABLE t (a TIMESTAMP)")
        # Note: SQLGlot 30.x preserves types as-is
        # (no automatic NCHAR→GRAPHIC conversion)
        self.validate_identity("CREATE TABLE t (a NCHAR(10))")
        self.validate_identity("CREATE TABLE t (a NVARCHAR(100))")
        self.validate_identity("CREATE TABLE t (a GRAPHIC(10))")
        self.validate_identity("CREATE TABLE t (a VARGRAPHIC(100))")
        self.validate_identity("CREATE TABLE t (a DBCLOB)")
        self.validate_identity("CREATE TABLE t (a CLOB)")
        self.validate_identity("CREATE TABLE t (a CHAR(10), b GRAPHIC(10))")
        self.validate_identity("CREATE TABLE t (a VARCHAR(100), b VARGRAPHIC(100))")

        # Test FETCH FIRST syntax
        self.validate_identity("SELECT * FROM t FETCH FIRST 10 ROWS ONLY")
        self.validate_identity("SELECT * FROM t FETCH FIRST ROW ONLY")

        # Test OFFSET syntax
        self.validate_identity("SELECT * FROM t OFFSET 5 ROWS")
        self.validate_identity("SELECT * FROM t OFFSET 5 ROWS FETCH FIRST 10 ROWS ONLY")

        # Test CURRENT_DATE and CURRENT_TIMESTAMP
        self.validate_all(
            "SELECT CURRENT_DATE",
            write={
                "db2": "SELECT CURRENT DATE FROM SYSIBM.SYSDUMMY1",
            },
        )
        self.validate_all(
            "SELECT CURRENT_TIMESTAMP",
            write={
                "db2": "SELECT CURRENT TIMESTAMP FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Test concatenation with ||
        self.validate_identity("SELECT a || b FROM t")
        self.validate_identity("SELECT a || b || c FROM t")

        # Test POSSTR function (Db2's string position function)
        self.validate_all(
            "SELECT STRPOS(haystack, needle)",
            write={
                "db2": "SELECT POSSTR(haystack, needle) FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Test boolean conversion (Db2 uses 0/1 for boolean)
        self.validate_all(
            "SELECT TRUE, FALSE",
            write={
                "db2": "SELECT 1, 0 FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Test DAYOFWEEK and DAYOFYEAR extracts
        self.validate_all(
            "SELECT EXTRACT(DAYOFWEEK FROM date_col)",
            write={
                "db2": "SELECT DAYOFWEEK(date_col) FROM SYSIBM.SYSDUMMY1",
            },
        )

        self.validate_all(
            "SELECT EXTRACT(DAYOFYEAR FROM date_col)",
            write={
                "db2": "SELECT DAYOFYEAR(date_col) FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Test VARCHAR_FORMAT (Db2's time to string function)
        self.validate_all(
            "SELECT TIME_TO_STR(timestamp_col, 'YYYY-MM-DD')",
            write={
                "db2": "SELECT VARCHAR_FORMAT(timestamp_col, 'YYYY-MM-DD') FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Test DATEDIFF conversion
        self.validate_all(
            "SELECT DATEDIFF(date1, date2)",
            write={
                "db2": "SELECT DAYS(date1) - DAYS(date2) FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Test joins
        self.validate_identity("SELECT * FROM t1 INNER JOIN t2 ON t1.id = t2.id")
        self.validate_identity("SELECT * FROM t1 LEFT JOIN t2 ON t1.id = t2.id")
        self.validate_identity("SELECT * FROM t1 RIGHT JOIN t2 ON t1.id = t2.id")

        # Test subqueries
        self.validate_identity("SELECT * FROM (SELECT a, b FROM t1) AS subq")

        # Test aggregations
        self.validate_identity("SELECT COUNT(*) FROM t")
        self.validate_identity("SELECT SUM(amount) FROM t")
        self.validate_identity("SELECT AVG(amount) FROM t")
        self.validate_identity("SELECT MIN(amount), MAX(amount) FROM t")

        # Test GROUP BY and HAVING
        self.validate_identity("SELECT category, COUNT(*) FROM t GROUP BY category")
        self.validate_identity(
            "SELECT category, COUNT(*) FROM t GROUP BY category HAVING COUNT(*) > 5"
        )

        # Test ORDER BY
        self.validate_identity("SELECT * FROM t ORDER BY a")
        self.validate_identity("SELECT * FROM t ORDER BY a DESC")
        self.validate_identity("SELECT * FROM t ORDER BY a, b DESC")

        # Test CASE expressions
        self.validate_identity("SELECT CASE WHEN a > 0 THEN 'positive' ELSE 'negative' END FROM t")
        self.validate_identity(
            "SELECT CASE a WHEN 1 THEN 'one' WHEN 2 THEN 'two' ELSE 'other' END FROM t"
        )

        # Test IN clause
        self.validate_identity("SELECT * FROM t WHERE a IN (1, 2, 3)")
        self.validate_all(
            "SELECT * FROM t WHERE a NOT IN (1, 2, 3)",
            write={
                "db2": "SELECT * FROM t WHERE NOT a IN (1, 2, 3)",
            },
        )

        # Test BETWEEN
        self.validate_identity("SELECT * FROM t WHERE a BETWEEN 1 AND 10")

        # Test LIKE
        self.validate_identity("SELECT * FROM t WHERE name LIKE 'John%'")

        # Test NULL handling
        self.validate_identity("SELECT * FROM t WHERE a IS NULL")
        self.validate_all(
            "SELECT * FROM t WHERE a IS NOT NULL",
            write={
                "db2": "SELECT * FROM t WHERE NOT a IS NULL",
            },
        )
        self.validate_identity("SELECT COALESCE(a, b, c) FROM t")

        # Test UNION
        self.validate_identity("SELECT a FROM t1 UNION SELECT a FROM t2")
        self.validate_identity("SELECT a FROM t1 UNION ALL SELECT a FROM t2")

        # Test WITH (CTE)
        self.validate_identity("WITH cte AS (SELECT * FROM t1) SELECT * FROM cte")

        # Test INSERT
        self.validate_identity("INSERT INTO t (a, b) VALUES (1, 2)")

        # Test UPDATE
        self.validate_identity("UPDATE t SET a = 1 WHERE b = 2")

        # Test DELETE
        self.validate_identity("DELETE FROM t WHERE a = 1")

        # Test CREATE TABLE
        # (Note: SQLGlot 30.x normalizes INT to INTEGER)
        self.validate_identity("CREATE TABLE t (id INTEGER, name VARCHAR(100))")

        # Test DROP TABLE
        self.validate_identity("DROP TABLE t")

        # Test MAX/MIN with GREATEST/LEAST
        self.validate_all(
            "SELECT MAX(a, b, c)",
            write={
                "db2": "SELECT GREATEST(a, b, c) FROM SYSIBM.SYSDUMMY1",
            },
        )

        self.validate_all(
            "SELECT MIN(a, b, c)",
            write={
                "db2": "SELECT LEAST(a, b, c) FROM SYSIBM.SYSDUMMY1",
            },
        )

    def test_null_ordering(self):
        self.validate_identity("SELECT * FROM t ORDER BY x ASC")
        self.validate_identity("SELECT * FROM t ORDER BY x")
        self.validate_identity("SELECT * FROM t ORDER BY x DESC")
        self.validate_identity("SELECT * FROM t ORDER BY x ASC NULLS FIRST")
        self.validate_identity("SELECT * FROM t ORDER BY x DESC NULLS LAST")

    def test_typed_division(self):
        self.validate_identity("SELECT 5 / 2 FROM SYSIBM.SYSDUMMY1")
        self.validate_identity("SELECT a / b FROM t")
        self.validate_identity("SELECT 5.0 / 2.0 FROM SYSIBM.SYSDUMMY1")
        self.validate_identity(
            "SELECT CAST(5 AS DECIMAL) / CAST(2 AS DECIMAL) FROM SYSIBM.SYSDUMMY1"
        )

    def test_strip_modifiers(self):
        # Note: SQLGlot 30.x strips these Spark-specific modifiers when
        # generating Db2 SQL. This is correct behavior as Db2 doesn't support
        # these clauses.
        self.validate_all(
            "SELECT * FROM t CLUSTER BY x",
            write={
                "db2": "SELECT * FROM t",
                "spark": "SELECT * FROM t CLUSTER BY x",
            },
        )

        self.validate_all(
            "SELECT * FROM t DISTRIBUTE BY x",
            write={
                "db2": "SELECT * FROM t",
                "spark": "SELECT * FROM t DISTRIBUTE BY x NULLS LAST",
            },
        )

        self.validate_all(
            "SELECT * FROM t SORT BY x",
            write={
                "db2": "SELECT * FROM t",
                "spark": "SELECT * FROM t SORT BY x NULLS LAST",
            },
        )

        self.validate_all(
            "SELECT * FROM t CLUSTER BY y DISTRIBUTE BY x SORT BY z",
            write={
                "db2": "SELECT * FROM t",
                "spark": (
                    "SELECT * FROM t CLUSTER BY y DISTRIBUTE BY x NULLS LAST SORT BY z NULLS LAST"
                ),
            },
        )

    def test_nchar_nvarchar_transpilation(self):
        # Test that NCHAR/NVARCHAR are preserved as-is in SQLGlot 30.x.
        # Both NCHAR and GRAPHIC are valid Db2 types.
        self.validate_all(
            "CREATE TABLE t (a NCHAR(10))",
            write={
                "db2": "CREATE TABLE t (a NCHAR(10))",  # Preserved as-is
                "postgres": "CREATE TABLE t (a CHAR(10))",
                "mysql": "CREATE TABLE t (a CHAR(10))",
                "snowflake": "CREATE TABLE t (a CHAR(10))",
            },
        )

        # Test that NVARCHAR is preserved as-is in SQLGlot 30.x.
        # Both NVARCHAR and VARGRAPHIC are valid Db2 types.
        self.validate_all(
            "CREATE TABLE t (a NVARCHAR(100))",
            write={
                "db2": "CREATE TABLE t (a NVARCHAR(100))",  # Preserved as-is
                "postgres": "CREATE TABLE t (a VARCHAR(100))",
                "mysql": "CREATE TABLE t (a VARCHAR(100))",
                "snowflake": "CREATE TABLE t (a VARCHAR(100))",
            },
        )

    def test_variable_tokens(self):
        self.validate_identity("SELECT @var FROM SYSIBM.SYSDUMMY1")
        self.validate_identity("SET @var = 1")

    def test_uuid_type_conversion(self):
        """Test that PostgreSQL UUID type is converted to CHAR(36) in Db2"""
        # CREATE TABLE with UUID column
        self.validate_all(
            "CREATE TABLE patients (patient_id UUID NOT NULL)",
            write={
                "db2": "CREATE TABLE patients (patient_id CHAR(36) NOT NULL)",
            },
        )

        # CREATE TABLE with UUID and other types
        self.validate_all(
            "CREATE TABLE users (id UUID, name VARCHAR(100), created_at TIMESTAMP)",
            write={
                "db2": "CREATE TABLE users (id CHAR(36), name VARCHAR(100), created_at TIMESTAMP)",  # noqa: E501
            },
        )

    def test_uuid_default_value(self):
        """Test that gen_random_uuid() DEFAULT is removed in Db2

        Db2 doesn't have UUID generation functions. The DEFAULT clause is removed
        to avoid issues with primary keys (a static default like '0' would cause
        duplicate key violations). Users must handle UUID generation in their
        application code or via Db2 triggers.
        """
        # CREATE TABLE with DEFAULT gen_random_uuid()
        self.validate_all(
            "CREATE TABLE patients (patient_id UUID DEFAULT gen_random_uuid() NOT NULL)",
            write={
                "db2": "CREATE TABLE patients (patient_id CHAR(36) NOT NULL)",
            },
        )

        # CREATE TABLE with multiple columns including UUID with DEFAULT
        self.validate_all(
            """CREATE TABLE public.patients (
                patient_id UUID DEFAULT gen_random_uuid() NOT NULL,
                week_of_birth DATE NOT NULL,
                CONSTRAINT patients_pk PRIMARY KEY (patient_id)
            )""",
            write={
                "db2": "CREATE TABLE public.patients (patient_id CHAR(36) NOT NULL, week_of_birth DATE NOT NULL, CONSTRAINT patients_pk PRIMARY KEY (patient_id))",  # noqa: E501
            },
        )

    def test_uuid_cast_removal(self):
        """Test that CAST to UUID is removed in Db2"""
        # Simple UUID cast in SELECT
        self.validate_all(
            "SELECT '550e8400-e29b-41d4-a716-446655440000'::UUID AS patient_id",
            write={
                "db2": "SELECT '550e8400-e29b-41d4-a716-446655440000' AS patient_id FROM SYSIBM.SYSDUMMY1",  # noqa: E501
            },
        )

        # UUID cast in INSERT
        self.validate_all(
            "INSERT INTO patients (patient_id) VALUES ('8e4808ee-c1f3-4deb-a60a-71b7b8425b3b'::UUID)",  # noqa: E501
            write={
                "db2": "INSERT INTO patients (patient_id) VALUES ('8e4808ee-c1f3-4deb-a60a-71b7b8425b3b')",  # noqa: E501
            },
        )

        # Multiple UUID casts in INSERT
        self.validate_all(
            """INSERT INTO patients (patient_id, week_of_birth) VALUES
                ('8e4808ee-c1f3-4deb-a60a-71b7b8425b3b'::UUID, '2020-01-01'),
                ('bd829f47-cd1e-4135-99b9-f24bd19a6934'::UUID, '2001-02-01')""",
            write={
                "db2": "INSERT INTO patients (patient_id, week_of_birth) VALUES ('8e4808ee-c1f3-4deb-a60a-71b7b8425b3b', '2020-01-01'), ('bd829f47-cd1e-4135-99b9-f24bd19a6934', '2001-02-01')",  # noqa: E501
            },
        )

        # UUID cast in WHERE clause
        self.validate_all(
            "SELECT * FROM patients WHERE patient_id = '550e8400-e29b-41d4-a716-446655440000'::UUID",  # noqa: E501
            write={
                "db2": "SELECT * FROM patients WHERE patient_id = '550e8400-e29b-41d4-a716-446655440000'",  # noqa: E501
            },
        )

    def test_select_without_from(self):
        """Test that SELECT without FROM adds SYSIBM.SYSDUMMY1"""
        # Simple SELECT without FROM
        self.validate_all(
            "SELECT 1",
            write={
                "db2": "SELECT 1 FROM SYSIBM.SYSDUMMY1",
            },
        )

        # SELECT with expression without FROM
        self.validate_all(
            "SELECT 1 + 1",
            write={
                "db2": "SELECT 1 + 1 FROM SYSIBM.SYSDUMMY1",
            },
        )

        # SELECT with function without FROM
        self.validate_all(
            "SELECT CURRENT_DATE",
            write={
                "db2": "SELECT CURRENT DATE FROM SYSIBM.SYSDUMMY1",
            },
        )

        # SELECT with FROM should not add SYSIBM.SYSDUMMY1
        self.validate_identity("SELECT * FROM users")
        self.validate_identity("SELECT id, name FROM users")

        # Subquery without FROM in outer query
        self.validate_all(
            "SELECT (SELECT COUNT(*) FROM users)",
            write={
                "db2": "SELECT (SELECT COUNT(*) FROM users) FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Subquery without FROM in inner query
        self.validate_all(
            "SELECT * FROM (SELECT 1) AS subq",
            write={
                "db2": "SELECT * FROM (SELECT 1 FROM SYSIBM.SYSDUMMY1) AS subq",
            },
        )

        # Both outer and inner queries without FROM
        self.validate_all(
            "SELECT (SELECT 1)",
            write={
                "db2": "SELECT (SELECT 1 FROM SYSIBM.SYSDUMMY1) FROM SYSIBM.SYSDUMMY1",
            },
        )

        # Nested subqueries with mixed FROM clauses
        self.validate_all(
            "SELECT * FROM (SELECT (SELECT 1) AS val FROM users) AS subq",
            write={
                "db2": "SELECT * FROM (SELECT (SELECT 1 FROM SYSIBM.SYSDUMMY1) AS val FROM users) AS subq",  # noqa: E501
            },
        )

    def test_date_str_to_date(self):
        """Test DATE_STR_TO_DATE function conversion for SQLMesh compatibility."""
        self.validate_all(
            "SELECT DATE_STR_TO_DATE('2024-01-15')",
            write={
                "db2": "SELECT DATE('2024-01-15') FROM SYSIBM.SYSDUMMY1",
            },
        )
        self.validate_all(
            "SELECT DATE_STR_TO_DATE(order_date) FROM orders",
            write={
                "db2": "SELECT DATE(order_date) FROM orders",
            },
        )

    def test_time_str_to_time(self):
        """Test TIME_STR_TO_TIME function conversion for SQLMesh compatibility."""
        self.validate_all(
            "SELECT TIME_STR_TO_TIME('14:30:00')",
            write={
                "db2": "SELECT TIME('14:30:00') FROM SYSIBM.SYSDUMMY1",
            },
        )
        self.validate_all(
            "SELECT TIME_STR_TO_TIME(order_time) FROM orders",
            write={
                "db2": "SELECT TIME(order_time) FROM orders",
            },
        )

    def test_spark_to_db2(self):
        """Test Spark SQL -> Db2 transpilation.

        ibis-framework generates Spark-style SQL internally when targeting the
        Db2 backend, so correct Spark -> Db2 transpilation is critical for the
        ibis integration to work.

        All cases use only a `read` entry.  The first argument is always the
        expected Db2 output (valid Db2 SQL), which is what validate_all()
        requires: the first argument is always parsed with read='db2'.
        """
        # --- LIMIT / OFFSET ---
        # Spark LIMIT -> Db2 FETCH FIRST
        self.validate_all(
            "SELECT * FROM t FETCH FIRST 10 ROWS ONLY",
            read={"spark": "SELECT * FROM t LIMIT 10"},
        )

        # Spark LIMIT + OFFSET -> Db2 OFFSET ROWS FETCH FIRST
        self.validate_all(
            "SELECT * FROM t OFFSET 5 ROWS FETCH FIRST 10 ROWS ONLY",
            read={"spark": "SELECT * FROM t LIMIT 10 OFFSET 5"},
        )

        # Spark ORDER BY + LIMIT -> Db2 ORDER BY NULLS LAST + FETCH FIRST
        # (Spark's default null ordering DESC NULLS LAST is preserved in Db2)
        self.validate_all(
            "SELECT * FROM t ORDER BY a DESC NULLS LAST FETCH FIRST 5 ROWS ONLY",
            read={"spark": "SELECT * FROM t ORDER BY a DESC LIMIT 5"},
        )

        # --- TYPE MAPPING ---
        # Spark INT/STRING/BINARY/BOOLEAN/BIGINT/FLOAT/DOUBLE -> Db2 equivalents
        self.validate_all(
            "CREATE TABLE t (a INTEGER, b CLOB, c BLOB, d BOOLEAN, e BIGINT, f FLOAT, g DOUBLE)",
            read={
                "spark": "CREATE TABLE t (a INT, b STRING, c BINARY, d BOOLEAN, e BIGINT, f FLOAT, g DOUBLE)"  # noqa: E501
            },
        )

        # Spark TINYINT -> Db2 SMALLINT (Db2 has no TINYINT)
        self.validate_all(
            "CREATE TABLE t (a SMALLINT, b SMALLINT, c TIMESTAMP, d DATE)",
            read={"spark": "CREATE TABLE t (a TINYINT, b SMALLINT, c TIMESTAMP, d DATE)"},
        )

        # --- BOOLEAN LITERALS ---
        # Spark TRUE/FALSE -> Db2 1/0
        self.validate_all(
            "SELECT 1, 0 FROM t",
            read={"spark": "SELECT TRUE, FALSE FROM t"},
        )

        # Boolean literal in CTE WHERE clause
        self.validate_all(
            "WITH cte AS (SELECT id FROM t WHERE active = 1) SELECT * FROM cte",
            read={
                "spark": "WITH cte AS (SELECT id FROM t WHERE active = TRUE) SELECT * FROM cte"
            },
        )

        # --- SELECT WITHOUT FROM ---
        # Spark SELECT literal -> Db2 adds SYSIBM.SYSDUMMY1
        self.validate_all(
            "SELECT 1 FROM SYSIBM.SYSDUMMY1",
            read={"spark": "SELECT 1"},
        )

        # Spark CURRENT_TIMESTAMP() -> Db2 CURRENT TIMESTAMP + SYSIBM.SYSDUMMY1
        self.validate_all(
            "SELECT CURRENT TIMESTAMP FROM SYSIBM.SYSDUMMY1",
            read={"spark": "SELECT CURRENT_TIMESTAMP()"},
        )

        # --- ILIKE ---
        # Db2 has no ILIKE; transpiled to LOWER(col) LIKE LOWER(pattern)
        self.validate_all(
            "SELECT * FROM t WHERE LOWER(name) LIKE LOWER('%foo%')",
            read={"spark": "SELECT * FROM t WHERE name ILIKE '%foo%'"},
        )

        # --- TRY_CAST ---
        # Db2 has no TRY_CAST; falls back to plain CAST
        self.validate_all(
            "SELECT CAST(val AS INTEGER) FROM t",
            read={"spark": "SELECT TRY_CAST(val AS INT) FROM t"},
        )

        # --- DATEDIFF ---
        # Spark DATEDIFF(d1, d2) -> Db2 DAYS(CAST(d1 AS DATE)) - DAYS(CAST(d2 AS DATE))
        # (Spark parses column references differently from plain DATEDIFF)
        self.validate_all(
            "SELECT DAYS(CAST(d1 AS DATE)) - DAYS(CAST(d2 AS DATE)) FROM t",
            read={"spark": "SELECT DATEDIFF(d1, d2) FROM t"},
        )

        # --- WINDOW FUNCTIONS ---
        # ROW_NUMBER: Spark default null ordering (NULLS LAST) is preserved in Db2
        self.validate_all(
            "SELECT ROW_NUMBER() OVER (PARTITION BY dept ORDER BY salary DESC NULLS LAST) FROM t",
            read={
                "spark": "SELECT ROW_NUMBER() OVER (PARTITION BY dept ORDER BY salary DESC) FROM t"
            },
        )

        # RANK: same NULLS LAST preservation
        self.validate_all(
            "SELECT RANK() OVER (ORDER BY score DESC NULLS LAST) FROM t",
            read={"spark": "SELECT RANK() OVER (ORDER BY score DESC) FROM t"},
        )

        # --- STRIP SPARK-ONLY MODIFIERS ---
        # CLUSTER BY, DISTRIBUTE BY, SORT BY have no Db2 equivalent -> stripped
        self.validate_all(
            "SELECT * FROM t",
            read={"spark": "SELECT * FROM t CLUSTER BY x"},
        )

        self.validate_all(
            "SELECT * FROM t",
            read={"spark": "SELECT * FROM t DISTRIBUTE BY x"},
        )

        self.validate_all(
            "SELECT * FROM t",
            read={"spark": "SELECT * FROM t SORT BY x"},
        )

        # --- ADDITIONAL TYPE MAPPING ---
        # Spark VARCHAR(n) -> Db2 CLOB (Spark treats VARCHAR as unbounded string)
        self.validate_all(
            "SELECT CAST(val AS CLOB) FROM t",
            read={"spark": "SELECT CAST(val AS VARCHAR(50)) FROM t"},
        )

        # Spark TIMESTAMPTZ -> Db2 TIMESTAMP (Db2 has no timezone-aware timestamp type)
        self.validate_all(
            "CREATE TABLE t (a TIMESTAMP)",
            read={"spark": "CREATE TABLE t (a TIMESTAMPTZ)"},
        )

        # Spark TEXT -> Db2 CLOB
        self.validate_all(
            "CREATE TABLE t (a CLOB)",
            read={"spark": "CREATE TABLE t (a TEXT)"},
        )

    def test_json_object(self):
        """Test that JSON_OBJECT uses 'VALUE' keyword, not colon (issue #24).

        Db2 follows the SQL standard: JSON_OBJECT('key' VALUE expr).
        sqlglot's default is ':' (SQL Server style) which is invalid in Db2.
        The leading space in JSON_KEY_VALUE_PAIR_SEP = ' VALUE' is required
        because the base generator appends the separator directly onto the key.
        """
        # Exact query from the issue report — Db2 round-trip
        self.validate_identity(
            "SELECT JSON_OBJECT('record_id' VALUE r.record_id) AS json_record "
            "FROM records AS r "
            "INNER JOIN record_types AS rt ON r.record_type_id = rt.record_type_id"
        )

        # Multiple key-value pairs
        self.validate_identity(
            "SELECT JSON_OBJECT('a' VALUE 1, 'b' VALUE 2) FROM SYSIBM.SYSDUMMY1"
        )

        # Transpile from T-SQL colon style into Db2 VALUE style
        self.validate_all(
            "SELECT JSON_OBJECT('key' VALUE val) FROM t",
            read={"tsql": "SELECT JSON_OBJECT('key': val) FROM t"},
        )

    def test_special_registers(self):
        """CURRENT DATE / CURRENT TIME / CURRENT TIMESTAMP, written with a space as in Db2.

        Before, "SELECT CURRENT DATE" parsed as a column named CURRENT with the alias DATE and
        was written back as "SELECT CURRENT AS DATE", and "WHERE d = CURRENT DATE" did not parse.
        """
        for sql, node in (
            ("SELECT CURRENT DATE FROM SYSIBM.SYSDUMMY1", exp.CurrentDate),
            ("SELECT CURRENT TIME FROM SYSIBM.SYSDUMMY1", exp.CurrentTime),
            ("SELECT CURRENT TIMESTAMP FROM SYSIBM.SYSDUMMY1", exp.CurrentTimestamp),
        ):
            with self.subTest(sql):
                self.assertIsInstance(self.validate_identity(sql).selects[0], node)

        self.validate_identity("SELECT * FROM t WHERE d = CURRENT DATE")
        self.validate_identity("SELECT * FROM t WHERE ts < CURRENT TIMESTAMP ORDER BY ts")
        self.validate_identity("SELECT YEAR(CURRENT DATE) FROM SYSIBM.SYSDUMMY1")
        # The underscore spelling is also valid Db2 and keeps working
        self.validate_identity(
            "SELECT CURRENT_DATE FROM SYSIBM.SYSDUMMY1",
            "SELECT CURRENT DATE FROM SYSIBM.SYSDUMMY1",
        )
        # Other registers that merely start with the same words are not split up
        self.assertIsNone(
            self.parse_one("SELECT CURRENT TIMEZONE FROM SYSIBM.SYSDUMMY1").find(exp.CurrentTime)
        )

    def test_labeled_durations(self):
        """Db2 date arithmetic uses labeled durations (expression DAYS, MONTHS, HOURS, ...).

        Before, "d + 3 DAYS" in a SELECT list parsed as "d + 3 AS DAYS", and in a WHERE clause
        "CURRENT DATE + 1 DAY" did not parse. ANSI INTERVAL literals were written as INTERVAL,
        which Db2 does not support.
        """
        expression = self.validate_identity("SELECT check_in + 3 DAYS FROM r")
        self.assertIsInstance(expression.selects[0].expression, exp.Interval)

        self.validate_identity(
            "SELECT * FROM t WHERE d BETWEEN CURRENT DATE - 7 DAYS AND CURRENT DATE"
        )
        self.validate_identity("SELECT * FROM t WHERE ts > CURRENT TIMESTAMP - 2 HOURS")
        self.validate_identity("SELECT * FROM t WHERE d <= CURRENT DATE + ? DAYS")
        self.validate_identity("SELECT * FROM t WHERE d <= CURRENT DATE + t.lead DAYS")
        self.validate_identity("SELECT * FROM t WHERE d <= CURRENT DATE + (n + 1) DAYS")
        self.validate_identity("SELECT 3 MONTHS + d FROM t")
        self.validate_identity(
            "SELECT * FROM t WHERE d = CURRENT DATE + 1 DAY",
            "SELECT * FROM t WHERE d = CURRENT DATE + 1 DAYS",
        )
        self.validate_identity(
            "SELECT d + 1 YEAR - 2 MONTHS + 30 MINUTE FROM t",
            "SELECT d + 1 YEARS - 2 MONTHS + 30 MINUTES FROM t",
        )
        self.validate_identity("SELECT ts - 5 SECONDS - 10 MICROSECONDS FROM t")

        # Unchanged: the DAYS() function, and a duration keyword used as a plain column alias
        self.validate_identity("SELECT DAYS(check_out) - DAYS(check_in) AS nights FROM r")
        self.validate_identity("SELECT 3 DAYS FROM t", "SELECT 3 AS DAYS FROM t")

        # ANSI / PostgreSQL intervals become Db2 labeled durations
        self.validate_all(
            "SELECT CURRENT DATE + 7 DAYS FROM SYSIBM.SYSDUMMY1",
            read={
                "postgres": "SELECT CURRENT_DATE + INTERVAL '7 days'",
                "snowflake": "SELECT CURRENT_DATE + INTERVAL '7 DAY'",
            },
        )
        self.validate_all(
            "SELECT ts - 2 HOURS FROM t",
            read={"postgres": "SELECT ts - INTERVAL '2' HOUR FROM t"},
        )

        # Numeric amounts keep their value and sign in other dialects
        self.validate_all(
            "SELECT check_in + 3 DAYS FROM r",
            write={
                "oracle": "SELECT check_in + INTERVAL '3' DAY FROM r",
                "postgres": "SELECT check_in + INTERVAL '3 DAY' FROM r",
            },
        )
        for amount in ("-3", "(-3)"):
            with self.subTest(amount):
                self.validate_all(
                    f"SELECT d - {amount} DAYS FROM t",
                    write={
                        "db2": "SELECT d - (-3) DAYS FROM t",
                        "oracle": "SELECT d - INTERVAL '-3' DAY FROM t",
                        "postgres": "SELECT d - INTERVAL '-3 DAY' FROM t",
                    },
                )
        self.validate_identity("SELECT ts + 1.5 SECONDS FROM t")
        self.validate_identity("SELECT d + 1E1 DAYS FROM t")

    @unittest.skipIf(__version_tuple__ < (30, 23), "temporal queries need sqlglot 30.23 or later")
    def test_temporal_queries(self):
        """Db2 system-period and application-period (BUSINESS_TIME) temporal table queries.

        Before, FOR SYSTEM_TIME was written back as "FOR TIMESTAMP AS OF", FROM ... TO as a
        tuple, and FOR BUSINESS_TIME did not parse. All of these are invalid Db2.
        """
        self.validate_identity(
            "SELECT rate FROM rate_plan FOR SYSTEM_TIME AS OF '2026-11-01-00.00.00'"
        )
        self.validate_identity(
            "SELECT rate FROM rate_plan FOR SYSTEM_TIME FROM '2026-11-01' TO '2026-11-05'"
        )
        self.validate_identity(
            "SELECT rate FROM rate_plan FOR SYSTEM_TIME BETWEEN '2026-11-01' AND '2026-11-05'"
        )
        self.validate_identity("SELECT * FROM promotions FOR BUSINESS_TIME AS OF '2026-11-21'")
        self.validate_identity(
            "SELECT * FROM promotions FOR BUSINESS_TIME FROM '2026-11-01' TO '2026-12-01' "
            "WHERE id = 1"
        )
        self.validate_identity(
            "SELECT p.rate FROM rate_plan FOR SYSTEM_TIME AS OF CURRENT TIMESTAMP - 1 DAYS AS p"
        )

        # SQL Server temporal syntax transpiles to the same Db2 statement
        self.validate_all(
            "SELECT * FROM t FOR SYSTEM_TIME AS OF '2026-11-01'",
            read={"tsql": "SELECT * FROM t FOR SYSTEM_TIME AS OF '2026-11-01'"},
        )

    def test_sequence_reference(self):
        """Test NEXT VALUE FOR and PREVIOUS VALUE FOR sequence references"""
        self.validate_identity("INSERT INTO t (id, a) VALUES (NEXT VALUE FOR s.seq, 'x')")
        self.validate_identity("SELECT PREVIOUS VALUE FOR s.seq FROM SYSIBM.SYSDUMMY1")
        self.validate_identity("SELECT next, previous FROM t")
        self.validate_identity("SELECT NEXT(a), PREVIOUS(b) FROM t")
        self.validate_all(
            "INSERT INTO t (id, a) VALUES (NEXT VALUE FOR s.seq, 'x')",
            write={"tsql": "INSERT INTO t (id, a) VALUES (NEXT VALUE FOR s.seq, 'x')"},
        )

    def test_isolation_clause(self):
        """Test the isolation-clause WITH UR, WITH CS, WITH RR and WITH RS"""
        self.validate_identity("SELECT * FROM t WHERE a = 1 WITH UR")
        self.validate_identity("DELETE FROM t WHERE a = 1 WITH CS")
        self.validate_identity("UPDATE t SET a = 2 WHERE a = 1 WITH RR")
        self.validate_identity("INSERT INTO t (a) SELECT a FROM u WITH RS")
        self.validate_identity("SELECT a FROM t UNION SELECT a FROM u WITH UR")
        self.validate_identity("SELECT a FROM t UNION SELECT a FROM u ORDER BY a WITH UR")
        self.validate_all(
            "create table t2 as (select * from t) with no data",
            write={"db2": "CREATE TABLE t2 AS (SELECT * FROM t) WITH NO DATA"},
        )
        self.validate_all(
            "select * from t where a = 1 with ur",
            write={
                "db2": "SELECT * FROM t WHERE a = 1 WITH UR",
                "mysql": "SELECT * FROM t WHERE a = 1",
                "postgres": "SELECT * FROM t WHERE a = 1",
                "snowflake": "SELECT * FROM t WHERE a = 1",
                "spark": "SELECT * FROM t WHERE a = 1",
                "tsql": "SELECT * FROM t WHERE a = 1",
            },
        )


if __name__ == "__main__":
    unittest.main()
