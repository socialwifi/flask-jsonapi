import itertools
import math
import re
import typing

import flask

from urllib import parse

from flask_jsonapi import exceptions
from flask_jsonapi import utils


class QueryStringParser:
    def parse(self):
        raise NotImplementedError


class Pagination(QueryStringParser):
    def get_links(self, *args, **kwargs):
        raise NotImplementedError


class SizeNumberPagination(Pagination):
    def parse(self):
        size = flask.request.args.get('page[size]')
        number = flask.request.args.get('page[number]')
        if size is None and number is None:
            return {}
        elif size is None or number is None:
            raise exceptions.InvalidPage('One of page parameters wrongly or not specified.')
        else:
            try:
                size = int(size)
                number = int(number)
            except ValueError:
                raise exceptions.InvalidPage('Page parameters must be integers.')
            return {'size': size, 'number': number}

    def get_links(self, page_size, current_page, total_count):
        last_page = math.ceil(total_count / page_size)
        previous_page = current_page - 1 if current_page > 1 else None
        next_page = current_page + 1 if current_page < last_page else None
        return self._format_links(current_page, previous_page, next_page, last_page)

    def _format_links(self, current_page, previous_page, next_page, last_page):
        return {
            'self': self._get_page_link(current_page),
            'first': self._get_page_link(1),
            'previous': self._get_page_link(previous_page) if previous_page else None,
            'next': self._get_page_link(next_page) if next_page else None,
            'last': self._get_page_link(last_page),
        }

    def _get_page_link(self, page_number):
        query_args = [
            (key, value) for key, value in flask.request.args.items(multi=True) if key != 'page[number]'
        ]
        query_args.append(('page[number]', page_number))
        return '{}?{}'.format(self._get_endpoint_url(), parse.urlencode(query_args, safe='[],'))

    @staticmethod
    def _get_endpoint_url():
        endpoint = flask.request.headers.get('X-Original-Path')
        if endpoint:
            return parse.urljoin(flask.request.host_url, endpoint)
        return flask.request.base_url


class IncludeParser:
    def __init__(self, schema):
        self.schema = schema

    def parse(self):
        include_parameter = flask.request.args.get('include')
        if include_parameter:
            include_fields = tuple(include_parameter.replace('-', '_').split(','))
            try:
                self.schema().check_relations(include_fields)
            except ValueError as exc:
                raise exceptions.InvalidInclude(detail=str(exc))
            return include_fields
        else:
            return tuple()


class SparseFieldsParser:
    def __init__(self, schema):
        self.schema = schema

    def parse(self):
        sparse_fields = tuple(itertools.chain.from_iterable(self.get_sparse_fields()))
        if not sparse_fields:
            return None
        return sparse_fields

    def get_sparse_fields(self):
        for key, value in self.get_request_fields():
            resource = self.extract_resource(key)
            fields = self.extract_fields(value)
            if resource == self.schema.opts.type_:
                yield fields
            else:
                yield self.format_resource_paths(resource, fields)

    def get_request_fields(self):
        for key, value in flask.request.args.items(multi=True):
            if key.startswith('fields'):
                yield key, value

    def extract_resource(self, key):
        resource_regex = r'fields\[([a-zA-Z0-9\-\_\ ]+)\]'
        match = re.fullmatch(resource_regex, key)
        if match is None:
            raise exceptions.InvalidField(detail=key)
        resource = match.group(1)
        resource = resource.replace('-', '_')
        return resource

    def extract_fields(self, value):
        fields_regex = r'([a-zA-Z0-9\-\_\ ]+,?)+'
        match = re.fullmatch(fields_regex, value)
        if match is None:
            raise exceptions.InvalidField(detail=value)
        fields = value.replace('-', '_').split(',')
        return fields

    def format_resource_paths(self, resource, fields):
        return ['{}.{}'.format(resource, value) for value in fields]


class SortParser(QueryStringParser):
    def __init__(self, schema):
        self.schema = schema

    def parse(self) -> typing.Tuple[str]:
        sort_fields = flask.request.args.get('sort')
        if not sort_fields:
            return tuple()
        return tuple(self.get_model_sort_field(sort_field) for sort_field in sort_fields.split(','))

    def get_model_sort_field(self, sort_field) -> str:
        field_name = sort_field.replace('-', '')
        if not utils.field_exist(self.schema, field_name):
            raise exceptions.InvalidSort("{} has no attribute {}".format(self.schema.__name__, field_name))
        if utils.is_relationship(self.schema, field_name):
            raise exceptions.InvalidSort("You can't sort on {} because it is a relationship field".format(field_name))
        field = utils.get_model_field(self.schema, field_name)
        field = '-{}'.format(field) if sort_field.startswith('-') else field
        return field
