# -------------------------------------------------------------------------------------------------#
#                      DISCLAIMER OF WARRANTIES AND LIMITATION OF LIABILITY                       #
#                                                                                                 #
#  (C) COPYRIGHT International Business Machines Corp. 2026 All Rights Reserved             #
#  Licensed Materials - Property of IBM                                                           #
#                                                                                                 #
#  US Government Users Restricted Rights - Use, duplication or disclosure restricted by GSA ADP   #
#  Schedule Contract with IBM Corp.                                                               #
#                                                                                                 #
#  The following source code ("Sample") is owned by International Business Machines Corporation   #
#  or one of its subsidiaries ("IBM") and is copyrighted and licensed, not sold. You may use,     #
#  copy, modify, and distribute the Sample in any form without payment to IBM, for the purpose    #
#  of assisting you in the creation of Python applications using the ibm_db library.              #
#                                                                                                 #
#  The Sample code is provided to you on an "AS IS" basis, without warranty of any kind. IBM      #
#  HEREBY EXPRESSLY DISCLAIMS ALL WARRANTIES, EITHER EXPRESS OR IMPLIED, INCLUDING, BUT NOT       #
#  LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE.    #
#  Some jurisdictions do not allow for the exclusion or limitation of implied warranties, so the  #
#  above limitations or exclusions may not apply to you. IBM shall not be liable for any damages  #
#  you suffer as a result of using, copying, modifying or distributing the Sample, even if IBM    #
#  has been advised of the possibility of such damages.                                           #
# -------------------------------------------------------------------------------------------------#

from __future__ import annotations

import re
import typing as t

from sqlglot import exp, generator, transforms
from sqlglot.dialects.dialect import (
    max_or_greatest,
    min_or_least,
    no_ilike_sql,
    no_pivot_sql,
    no_trycast_sql,
    rename_func,
    trim_sql,
)

from db2_sqlglot.parser import Db2PreviousValueFor

# Interval units that have a Db2 labeled duration, keyed by singular or plural spelling.
_DURATION_UNIT_OF = {
    f"{unit}{suffix}": unit
    for unit in ("YEAR", "MONTH", "DAY", "HOUR", "MINUTE", "SECOND", "MICROSECOND")
    for suffix in ("", "S")
}
_NUMBER = re.compile(r"-?\d+(\.\d+)?")
# Operands a labeled duration accepts without parentheses (constant, column, host variable, ...)
_DURATION_OPERANDS = (exp.Literal, exp.Column, exp.Placeholder, exp.Paren, exp.Func)


def _add_sysibm_dual(expression: exp.Select) -> exp.Select:
    """
    Add SYSIBM.SYSDUMMY1 table for SELECT statements without FROM clause.
    Db2 requires a FROM clause in SELECT statements.
    """
    # Note: SQLGlot uses 'from_' (with underscore) as the key for FROM clauses
    if not expression.args.get("from_"):
        expression.set(
            "from_",
            exp.From(
                this=exp.Table(
                    this=exp.Identifier(this="SYSDUMMY1"), db=exp.Identifier(this="SYSIBM")
                )
            ),
        )
    return expression


def _date_add_sql(
    kind: str,
) -> t.Callable[[generator.Generator, exp.DateAdd | exp.DateSub], str]:
    def func(self: generator.Generator, expression: exp.DateAdd | exp.DateSub) -> str:
        this = self.sql(expression, "this")
        unit = expression.args.get("unit")
        value = self._simplify_unless_literal(expression.expression)

        if not isinstance(value, exp.Literal):
            self.unsupported("Cannot add non literal")

        value_sql = self.sql(value)
        unit_sql = self.sql(unit) if unit else "DAY"

        return f"{this} {kind} {value_sql} {unit_sql}"

    return func


class Db2(generator.Generator):
    LIMIT_FETCH = "FETCH"
    JOIN_HINTS = False
    TABLE_HINTS = False
    QUERY_HINTS = False
    NVL2_SUPPORTED = False
    LAST_DAY_SUPPORTS_DATE_PART = False

    # Db2 normalizes unquoted identifiers to uppercase
    # So we should not quote identifiers by default
    NORMALIZE_FUNCTIONS = "upper"
    IDENTIFIERS_CAN_START_WITH_DIGIT = True

    CONCAT_COALESCE = True

    # Db2 uses 'VALUE' keyword between key and value in JSON_OBJECT (SQL standard).
    # sqlglot's default is ':' (SQL Server style) which is invalid in Db2.
    # The leading space is required because the base generator concatenates the
    # separator directly onto the key with no gap, so " VALUE" produces the
    # correct Db2 syntax: 'key' VALUE value
    JSON_KEY_VALUE_PAIR_SEP = " VALUE"

    TYPE_MAPPING = {
        **generator.Generator.TYPE_MAPPING,
        # Db2 has native BOOLEAN type (since Db2 11.1)
        exp.DataType.Type.BOOLEAN: "BOOLEAN",
        # Db2 uses INTEGER, not INT
        exp.DataType.Type.INT: "INTEGER",
        # Other type mappings
        exp.DataType.Type.TINYINT: "SMALLINT",
        exp.DataType.Type.BINARY: "BLOB",
        exp.DataType.Type.VARBINARY: "BLOB",
        exp.DataType.Type.TEXT: "CLOB",
        exp.DataType.Type.NCHAR: "NCHAR",
        exp.DataType.Type.NVARCHAR: "NVARCHAR",
        exp.DataType.Type.TIMESTAMPTZ: "TIMESTAMP",
        exp.DataType.Type.DATETIME: "TIMESTAMP",
        # UUID is not a native Db2 type, use CHAR(36)
        exp.DataType.Type.UUID: "CHAR(36)",
    }

    AFTER_HAVING_MODIFIER_TRANSFORMS = {
        "cluster": lambda self, e: "",
        "distribute": lambda self, e: "",
        "sort": lambda self, e: "",
    }

    TRANSFORMS = {
        **generator.Generator.TRANSFORMS,
        exp.ArgMax: rename_func("MAX"),
        exp.ArgMin: rename_func("MIN"),
        exp.DateAdd: _date_add_sql("+"),
        exp.DateSub: _date_add_sql("-"),
        exp.DateDiff: lambda self, e: (
            f"{self.func('DAYS', e.this)} - {self.func('DAYS', e.expression)}"
        ),
        exp.DateStrToDate: lambda self, e: f"DATE({self.sql(e, 'this')})",
        exp.CurrentDate: lambda self, e: "CURRENT DATE",
        exp.CurrentTime: lambda self, e: "CURRENT TIME",
        exp.CurrentTimestamp: lambda self, e: "CURRENT TIMESTAMP",
        exp.ILike: no_ilike_sql,
        exp.Max: max_or_greatest,
        exp.Min: min_or_least,
        exp.Pivot: no_pivot_sql,
        exp.Select: transforms.preprocess([transforms.eliminate_distinct_on, _add_sysibm_dual]),
        exp.StrPosition: rename_func("POSSTR"),
        exp.StrToTime: lambda self, e: f"TIMESTAMP({self.sql(e, 'this')})",
        exp.TimeStrToTime: lambda self, e: f"TIME({self.sql(e, 'this')})",
        exp.TimeToStr: rename_func("VARCHAR_FORMAT"),
        exp.TryCast: no_trycast_sql,
        exp.Trim: trim_sql,
        Db2PreviousValueFor: lambda self, e: f"PREVIOUS VALUE FOR {self.sql(e, 'this')}",
    }

    def isolation_modifier(self, expression: exp.Expression) -> str:
        """
        Generate the isolation-clause of a statement, if it has one.
        """
        isolation = self.sql(expression, "isolation")
        return self.seg(f"WITH {isolation}") if isolation else ""

    def query_modifiers(self, expression: exp.Expression, *sqls: str) -> str:
        return f"{super().query_modifiers(expression, *sqls)}{self.isolation_modifier(expression)}"

    def update_sql(self, expression: exp.Update) -> str:
        return f"{super().update_sql(expression)}{self.isolation_modifier(expression)}"

    def delete_sql(self, expression: exp.Delete) -> str:
        return f"{super().delete_sql(expression)}{self.isolation_modifier(expression)}"

    # Note: Db2-specific types (GRAPHIC, VARGRAPHIC, DBCLOB) are automatically
    # handled by SQLGlot's default datatype_sql() when parsed as USERDEFINED
    # types. The 'kind' field preserves the original type name, so no custom
    # override needed.
    def extract_sql(self, expression: exp.Extract) -> str:
        this = self.sql(expression, "this")
        expression_sql = self.sql(expression, "expression")

        if this.upper() in ("DAYOFWEEK", "DAYOFYEAR"):
            return f"{this.upper()}({expression_sql})"

        return f"EXTRACT({this} FROM {expression_sql})"

    def offset_sql(self, expression: exp.Offset) -> str:
        return f"{super().offset_sql(expression)} ROWS"

    def fetch_sql(self, expression: exp.Fetch) -> str:
        count = expression.args.get("count")
        if count:
            return f" FETCH FIRST {self.sql(count)} ROWS ONLY"
        return " FETCH FIRST ROW ONLY"

    def interval_sql(self, expression: exp.Interval) -> str:
        """Write an interval as a Db2 labeled duration: ``7 DAYS``, ``(n + 1) MONTHS``.

        Db2 has no INTERVAL literal. Units without a labeled duration (WEEK, QUARTER, ...) and
        non-numeric interval strings keep the default output.
        """
        unit = expression.args.get("unit")
        value = expression.this
        unit_name = unit.name.upper() if isinstance(unit, exp.Var) else ""
        unit_name = _DURATION_UNIT_OF.get(unit_name, "")
        if not unit_name or value is None:
            return super().interval_sql(expression)

        if isinstance(value, exp.Literal) and value.is_string:
            if not _NUMBER.fullmatch(value.name.strip()):
                return super().interval_sql(expression)
            value = exp.Literal.number(value.name.strip())

        value_sql = self.sql(value)
        if not isinstance(value, _DURATION_OPERANDS) or value_sql.startswith("-"):
            value_sql = f"({value_sql})"
        return f"{value_sql} {unit_name}S"

    def version_sql(self, expression: exp.Version) -> str:
        """Db2 temporal queries: FOR SYSTEM_TIME / FOR BUSINESS_TIME ... AS OF, FROM ... TO,
        BETWEEN ... AND. sqlglot stores SYSTEM_TIME as "TIMESTAMP" and FROM / BETWEEN bounds
        as a tuple, neither of which is valid Db2."""
        period = expression.name.upper()
        period = "SYSTEM_TIME" if period == "TIMESTAMP" else period
        kind = expression.text("kind").upper()
        bounds = expression.expression
        if kind in ("FROM", "BETWEEN") and isinstance(bounds, exp.Tuple):
            if len(bounds.expressions) == 2:
                start, end = (self.sql(e) for e in bounds.expressions)
                return f"FOR {period} {kind} {start} {'TO' if kind == 'FROM' else 'AND'} {end}"
        return f"FOR {period} {kind} {self.sql(expression, 'expression')}"

    def cast_sql(self, expression: exp.Cast, safe_prefix: t.Optional[str] = None) -> str:
        """
        Override cast_sql to handle UUID casts.
        Since Db2 doesn't have native UUID type, we use CHAR(36).
        When casting to UUID, we just return the value without the cast.
        """
        # Check if casting to UUID
        to_type = expression.to
        if isinstance(to_type, exp.DataType) and to_type.this == exp.DataType.Type.UUID:
            # Just return the expression being cast, without the CAST
            return self.sql(expression.this)

        # For all other casts, use the default behavior
        return super().cast_sql(expression, safe_prefix)

    def columnconstraint_sql(self, expression: exp.ColumnConstraint) -> str:
        """
        Override columnconstraint_sql to handle UUID DEFAULT values.

        Db2 doesn't have native UUID generation functions like gen_random_uuid().
        We remove the DEFAULT clause entirely when it contains UUID generation,
        as there's no safe default value (e.g., '0' would cause primary key violations).

        Users must handle UUID generation via:
        - Application code (generate UUID before INSERT)
        - Db2 triggers (for database-side generation)
        - Alternative approaches (sequences, etc.)
        """
        kind = expression.args.get("kind")

        # Check if this is a DEFAULT constraint with UUID generation
        if isinstance(kind, exp.DefaultColumnConstraint):
            default_value = kind.this
            # Check if the default is a Uuid() function call
            if isinstance(default_value, exp.Uuid):
                # Remove the DEFAULT constraint entirely
                # Return empty string to skip this constraint
                return ""

        return super().columnconstraint_sql(expression)

    def boolean_sql(self, expression: exp.Boolean) -> str:
        return "1" if expression.this else "0"
