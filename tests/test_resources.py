import collections

from unittest import mock
from urllib import parse

import marshmallow_jsonapi
import pytest

from marshmallow_jsonapi import fields

from flask_jsonapi import filters_schema
from flask_jsonapi import resource_repository_views
from flask_jsonapi import resources
from flask_jsonapi.resource_repositories import repositories


class ExampleSchema(marshmallow_jsonapi.Schema):
    id = fields.UUID(required=True)
    body = fields.Str()

    class Meta:
        type_ = 'example'
        self_view_many = 'example_list'
        self_view = 'example_detail'
        self_view_kwargs = {'example_id': '<id>'}
        strict = True


def resource_factory(id=None, body=None):
    ExampleModel = collections.namedtuple('ExampleModel', 'id body')
    return ExampleModel(id=id, body=body)


def test_integration_get_list(api, jsonapi_client):
    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema

        def read_many(self, filters, sorting, pagination):
            return [
                resource_factory(id='f60717a3-7dc2-4f1a-bdf4-f2804c3127a4', body='heheh'),
                resource_factory(id='f60717a3-7dc2-4f1a-bdf4-f2804c3127a5', body='hihi'),
            ]

    api.route(ExampleListView, 'example_list', '/examples/')

    response = jsonapi_client.get('/examples/')

    assert response.status_code == 200
    result = response.get_json(force=True)
    assert result == {
        'data': [
            {
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                'type': 'example',
                'attributes': {
                    'body': 'heheh'
                }
            }, {
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a5',
                'type': 'example',
                'attributes': {
                    'body': 'hihi'
                },
            }
        ],
        'jsonapi': {
            'version': '1.0'
        },
        'meta': {
            'count': 2
        }
    }


def test_sorting(api, jsonapi_client):
    class ExampleRepository(repositories.ResourceRepository):
        pass

    class ExampleListView(resource_repository_views.ResourceRepositoryViewSet):
        schema = ExampleSchema
        repository = ExampleRepository

    api.repository(ExampleListView(), 'example', '/examples/')
    get_list_mock = mock.MagicMock()

    with mock.patch('flask_jsonapi.resource_repositories.repositories.ResourceRepository.get_list', get_list_mock):
        jsonapi_client.get('/examples/?sort=body')

    get_list_mock.assert_called_once_with({}, ('body',), {})


def test_integration_get_list_with_pagination(api, jsonapi_client):
    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema

        def read_many(self, filters, sorting, pagination):
            return [
                resource_factory(id='f60717a3-7dc2-4f1a-bdf4-f2804c3127a4', body='heheh'),
                resource_factory(id='f60717a3-7dc2-4f1a-bdf4-f2804c3127a5', body='hihi'),
            ]

        def get_count(self, filters):
            return 5

    api.route(ExampleListView, 'example_list', '/examples/')

    response = jsonapi_client.get('/examples/?page[size]=2&page[number]=1')

    assert response.status_code == 200
    result = response.get_json(force=True)
    assert result == {
        'data': [
            {
                'type': 'example',
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                'attributes': {
                    'body': 'heheh'
                }
            },
            {
                'type': 'example',
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a5',
                'attributes': {
                    'body': 'hihi'
                }
            }
        ],
        'links': {
            'self': 'http://localhost/examples/?page[size]=2&page[number]=1',
            'first': 'http://localhost/examples/?page[size]=2&page[number]=1',
            'previous': None,
            'next': 'http://localhost/examples/?page[size]=2&page[number]=2',
            'last': 'http://localhost/examples/?page[size]=2&page[number]=3'
        },
        'meta': {
            'count': 2
        },
        'jsonapi': {
            'version': '1.0'
        }
    }


def test_integration_bad_accept_header(api, test_client):
    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema

    api.route(ExampleListView, 'example_list', '/examples/')

    response = test_client.get('/examples/', headers={'accept': 'text/html'})

    assert response.status_code == 406
    assert response.get_json(force=True) == {
        'errors': [{
            'detail': 'Accept header must be application/vnd.api+json',
            'source': '',
            'status': 406,
            'title': 'InvalidRequestHeader'
        }],
        'jsonapi': {
            'version': '1.0'
        },
    }


def test_integration_bad_content_type_header(api, test_client):
    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema

    api.route(ExampleListView, 'example_list', '/examples/')

    response = test_client.post('/examples/', headers={'accept': 'application/vnd.api+json'})

    assert response.status_code == 415
    assert response.get_json(force=True) == {
        'errors': [{
            'detail': 'Content-Type header must be application/vnd.api+json',
            'source': '',
            'status': 415,
            'title': 'InvalidRequestHeader'
        }],
        'jsonapi': {
            'version': '1.0'
        },
    }


def test_integration_get_filtered_list(api, jsonapi_client):
    class ExampleFiltersSchema(filters_schema.FilterSchema):
        basic = filters_schema.FilterField()
        listed = filters_schema.ListFilterField()
        dumb_name = filters_schema.FilterField(attribute='renamed')
        integer = filters_schema.FilterField(type_=fields.Int)
        skipped_filter = filters_schema.FilterField()

    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema
        filter_schema = ExampleFiltersSchema()

        applied_filters = {}

        def read_many(self, filters, sorting, pagination):
            self.applied_filters.update(filters)
            return []

    api.route(ExampleListView, 'example_list', '/examples/')

    response = jsonapi_client.get(
        '/examples/?filter[basic]=text&filter[listed]=first,second&filter[dumb-name]=another&filter[integer]=3',
    )

    assert response.status_code == 200
    assert ExampleListView.applied_filters == {
        'basic': 'text',
        'listed': ['first', 'second'],
        'renamed': 'another',
        'integer': 3,
    }


@pytest.mark.parametrize('filter_value, escaped_filter_value', [
    ('4c{', '4c%7B'),
    ('4c}', '4c%7D'),
    ('a&b', 'a%26b'),
    ('a#b', 'a%23b'),
    ('a b', 'a+b'),
    ('a,b', 'a,b'),
])
def test_integration_pagination_links_escape_query_values(api, jsonapi_client, filter_value, escaped_filter_value):
    class ExampleFiltersSchema(filters_schema.FilterSchema):
        body = filters_schema.FilterField()

    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema
        filter_schema = ExampleFiltersSchema()

        def read_many(self, filters, sorting, pagination):
            return []

        def get_count(self, filters):
            return 5

    api.route(ExampleListView, 'example_list', '/examples/')
    request_query = parse.urlencode({'filter[body]': filter_value, 'page[size]': 2, 'page[number]': 2})

    response = jsonapi_client.get('/examples/?' + request_query)

    assert response.status_code == 200
    links = response.get_json(force=True)['links']
    link_prefix = 'http://localhost/examples/?filter[body]=' + escaped_filter_value + '&page[size]=2&page[number]='
    assert links == {
        'self': link_prefix + '2',
        'first': link_prefix + '1',
        'previous': link_prefix + '1',
        'next': link_prefix + '3',
        'last': link_prefix + '3',
    }
    next_link_query = parse.parse_qs(parse.urlsplit(links['next']).query)
    assert next_link_query == {'filter[body]': [filter_value], 'page[size]': ['2'], 'page[number]': ['3']}


def test_integration_pagination(api, jsonapi_client):
    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema

        applied_pagination = {}

        def read_many(self, filters, sorting, pagination):
            self.applied_pagination.update(pagination)
            return []

        def get_count(self, filters):
            return 0

    api.route(ExampleListView, 'example_list', '/examples/')

    response = jsonapi_client.get('/examples/?page[size]=100&page[number]=50')

    assert response.status_code == 200
    assert ExampleListView.applied_pagination == {
        'size': 100,
        'number': 50,
    }


def test_integration_create_resource(api, jsonapi_client):
    class ExampleListView(resources.ResourceList):
        schema = ExampleSchema

        def create(self, *args, **kwargs):
            return resource_factory(id='f60717a3-7dc2-4f1a-bdf4-f2804c3127a4', body='Nice body.')

    api.route(ExampleListView, 'example_list', '/examples/')

    response = jsonapi_client.post(
        '/examples/',
        json={
            'data': {
                'type': 'example',
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                'attributes': {
                    'body': "Nice body.",
                }
            }
        },
    )

    assert response.get_json(force=True) == {
        'data': {
            'type': 'example',
            'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
            'attributes': {
                'body': 'Nice body.'
            }
        },
        'jsonapi': {
            'version': '1.0'
        }
    }


def test_integration_create_resource_invalid_input(api, jsonapi_client):
    class TestSchema(marshmallow_jsonapi.Schema):
        id = fields.UUID()
        f1 = fields.Str(required=True)
        f2 = fields.Str(required=True)

        class Meta:
            type_ = 'test'
            strict = True

    class ExampleListView(resources.ResourceList):
        schema = TestSchema

        def create(self, *args, **kwargs):
            return resource_factory(id='f60717a3-7dc2-4f1a-bdf4-f2804c3127a4', body='Nice body.')

    api.route(ExampleListView, 'example_list', '/examples/')

    response = jsonapi_client.post(
        '/examples/',
        json={
            'data': {
                'type': 'test',
            }
        }
    )

    result = response.get_json(force=True)
    assert result == {
        'errors': mock.ANY,
        'jsonapi': {
            'version': '1.0'
        }
    }
    assert list(sorted(result['errors'], key=lambda x: x['source']['pointer'])) == [
        {
            'detail': 'Missing data for required field.',
            'source': {'pointer': '/data/attributes/f1'}
        }, {
            'detail': 'Missing data for required field.',
            'source': {'pointer': '/data/attributes/f2'}
        }
    ]


def test_integration_get(api, jsonapi_client):
    class ExampleDetailView(resources.ResourceDetail):
        schema = ExampleSchema

        def read(self, id):
            return resource_factory(id=id, body='Gwynbelidd')

    api.route(ExampleDetailView, 'example_detail', '/examples/<id>/')

    response = jsonapi_client.get('/examples/f60717a3-7dc2-4f1a-bdf4-f2804c3127a4/')

    result = response.get_json(force=True)
    assert response.status_code == 200
    assert result == {
        'data': {
            'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
            'type': 'example',
            'attributes': {
                'body': 'Gwynbelidd'
            }
        },
        'jsonapi': {
            'version': '1.0'
        }
    }


def test_integration_delete(api, jsonapi_client):

    class ExampleDetailView(resources.ResourceDetail):
        schema = ExampleSchema
        deleted_ids = []

        def destroy(self, id):
            self.deleted_ids.append(id)

    api.route(ExampleDetailView, 'example_detail', '/examples/<id>/')

    response = jsonapi_client.delete('/examples/f60717a3-7dc2-4f1a-bdf4-f2804c3127a4/')

    assert response.status_code == 204
    assert response.data == b''
    assert ExampleDetailView.deleted_ids == ['f60717a3-7dc2-4f1a-bdf4-f2804c3127a4']


def test_integration_patch(api, jsonapi_client):
    class ExampleDetailView(resources.ResourceDetail):
        schema = ExampleSchema

        def update(self, id, data, **kwargs):
            data.pop('id')
            return resource_factory(id=id, **data)

    api.route(ExampleDetailView, 'example_list', '/examples/<id>/')

    response = jsonapi_client.patch(
        '/examples/f60717a3-7dc2-4f1a-bdf4-f2804c3127a4/',
        json={
            'data': {
                'type': 'example',
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                'attributes': {
                    'body': 'Nice body.',
                }
            }
        }
    )

    assert response.get_json(force=True) == {
        'data': {
            'type': 'example',
            'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
            'attributes': {
                'body': 'Nice body.'
            }
        },
        'jsonapi': {
            'version': '1.0'
        }
    }


def test_integration_patch_with_empty_response(api, jsonapi_client):
    class ExampleDetailView(resources.ResourceDetail):
        schema = ExampleSchema

        def update(self, id, data, **kwargs):
            pass

    api.route(ExampleDetailView, 'example_list', '/examples/<id>/')

    response = jsonapi_client.patch(
        '/examples/f60717a3-7dc2-4f1a-bdf4-f2804c3127a4/',
        json={
            'data': {
                'type': 'example',
                'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                'attributes': {
                    'body': 'Nice body.',
                }
            }
        }
    )

    assert response.status_code == 204
    assert response.data == b''


def test_creating_view_with_dynamic_schema(api, jsonapi_client):
    class ExampleDetailView(resources.ResourceDetail):
        def read(self, id):
            return resource_factory(id=id, body='Gwynbelidd')

    api.route(ExampleDetailView, 'example_detail', '/examples/<id>/', view_kwargs={'schema': ExampleSchema})

    response = jsonapi_client.get('/examples/f60717a3-7dc2-4f1a-bdf4-f2804c3127a4/')

    result = response.get_json(force=True)
    assert result == {
        'data': {
            'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
            'type': 'example',
            'attributes': {
                'body': 'Gwynbelidd'
            }
        },
        'jsonapi': {
            'version': '1.0'
        }
    }


class TestAllowedActions:
    class ExampleDetailView(resources.AllowedActionsResourceDetailMixin, resources.ResourceDetail):
        schema = ExampleSchema

        def read(self, id):
            return resource_factory(id=id, body='xyz')

        def update(self, id, data, **kwargs):
            data.pop('id')
            return resource_factory(id=id, **data)

        def destroy(self, id):
            pass

    class ExampleListView(resources.AllowedActionsResourceListMixin, resources.ResourceList):
        schema = ExampleSchema

        def read_many(self, *args, **kwargs):
            return [
                resource_factory(id='11111111-1111-1111-1111-111111111111', body='one'),
                resource_factory(id='22222222-2222-2222-2222-222222222222', body='two'),
            ]

        def create(self, *args, **kwargs):
            return resource_factory(**kwargs['data'])

    def test_create_is_allowed(self, api, jsonapi_client):
        api.route(self.ExampleListView, 'example', '/examples', view_kwargs={
            'allowed_actions': (resources.Actions.create,)
        })

        response = jsonapi_client.post(
            '/examples',
            json={
                'data': {
                    'type': 'example',
                    'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                    'attributes': {
                        'body': "Nice body.",
                    }
                }
            },
        )

        assert response.status_code == 201

    def test_create_is_not_allowed(self, api, jsonapi_client):
        api.route(self.ExampleListView, 'example', '/examples')

        response = jsonapi_client.post(
            '/examples',
            json={
                'data': {
                    'type': 'example',
                    'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
                    'attributes': {
                        'body': "Nice body.",
                    }
                }
            },
        )

        assert response.status_code == 405
        result = response.get_json(force=True)
        assert len(result['errors']) == 1
        error = result['errors'][0]
        assert error['detail'] == 'Create is not allowed for this resource'

    def test_get_list_is_allowed(self, api, jsonapi_client):
        api.route(self.ExampleListView, 'example', '/examples', view_kwargs={
            'allowed_actions': (resources.Actions.read_many,)
        })

        response = jsonapi_client.get('/examples')

        assert response.status_code == 200
        results = response.get_json(force=True)
        assert len(results['data']) == 2

    def test_get_list_is_not_allowed(self, api, jsonapi_client):
        api.route(self.ExampleListView, 'example', '/examples')

        response = jsonapi_client.get('/examples')

        assert response.status_code == 405
        result = response.get_json(force=True)
        assert len(result['errors']) == 1
        error = result['errors'][0]
        assert error['detail'] == 'Fetch list is not allowed for this resource'

    def test_get_is_allowed(self, api, jsonapi_client):
        api.route(self.ExampleDetailView, 'example', '/examples/<id>', view_kwargs={
            'allowed_actions': (resources.Actions.read,)
        })

        response = jsonapi_client.get('/examples/11111111-1111-1111-1111-111111111111')

        assert response.status_code == 200
        result = response.get_json(force=True)
        assert result['data']['id'] == '11111111-1111-1111-1111-111111111111'

    def test_get_is_not_allowed(self, api, jsonapi_client):
        api.route(self.ExampleDetailView, 'example', '/examples/<id>')

        response = jsonapi_client.get('/examples/11111111-1111-1111-1111-111111111111')

        assert response.status_code == 405
        result = response.get_json(force=True)
        assert len(result['errors']) == 1
        error = result['errors'][0]
        assert error['detail'] == 'Fetch is not allowed for this resource'

    def test_patch_is_allowed(self, api, jsonapi_client):
        api.route(self.ExampleDetailView, 'example', '/examples/<id>', view_kwargs={
            'allowed_actions': (resources.Actions.update,)
        })

        response = jsonapi_client.patch(
            '/examples/11111111-1111-1111-1111-111111111111',
            json={
                'data': {
                    'type': 'example',
                    'id': '11111111-1111-1111-1111-111111111111',
                    'attributes': {
                        'body': 'two',
                    }
                }
            }
        )

        assert response.status_code == 200
        result = response.get_json(force=True)
        assert result['data']['attributes']['body'] == 'two'

    def test_patch_is_not_allowed(self, api, jsonapi_client):
        api.route(self.ExampleDetailView, 'example', '/examples/<id>')

        response = jsonapi_client.patch(
            '/examples/11111111-1111-1111-1111-111111111111',
            json={
                'data': {
                    'type': 'example',
                    'id': '11111111-1111-1111-1111-111111111111',
                    'attributes': {
                        'body': 'two',
                    }
                }
            }
        )

        assert response.status_code == 405
        result = response.get_json(force=True)
        assert len(result['errors']) == 1
        error = result['errors'][0]
        assert error['detail'] == 'Update is not allowed for this resource'

    def test_delete_is_allowed(self, api, jsonapi_client):
        api.route(self.ExampleDetailView, 'example', '/examples/<id>', view_kwargs={
            'allowed_actions': (resources.Actions.destroy,)
        })

        response = jsonapi_client.delete('/examples/11111111-1111-1111-1111-111111111111')

        assert response.status_code == 204

    def test_delete_is_not_allowed(self, api, jsonapi_client):
        api.route(self.ExampleDetailView, 'example', '/examples/<id>')

        response = jsonapi_client.delete('/examples/11111111-1111-1111-1111-111111111111')

        assert response.status_code == 405
        result = response.get_json(force=True)
        assert len(result['errors']) == 1
        error = result['errors'][0]
        assert error['detail'] == 'Delete is not allowed for this resource'


class TestPatchIdCheck:
    url = '/examples/f60717a3-7dc2-4f1a-bdf4-f2804c3127a4/'

    def make_view(self, api, update):
        class ExampleDetailView(resources.ResourceDetail):
            schema = ExampleSchema

            def update(self, id, data):
                return update(id, data)

        api.route(ExampleDetailView, 'example_detail', '/examples/<id>/')

    def test_mismatched_id_is_rejected_before_update(self, api, jsonapi_client):
        update = mock.Mock()
        self.make_view(api, update)

        response = jsonapi_client.patch(self.url, json={'data': {
            'type': 'example', 'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a5', 'attributes': {'body': 'x'}}})

        assert response.status_code == 409
        assert response.get_json(force=True)['errors'] == [{
            'status': 409,
            'title': 'Conflict',
            'detail': 'Resource id in the request body does not match the URL.',
            'source': {'pointer': '/data/id'},
        }]
        assert not update.called

    def test_missing_body_id_is_accepted(self, api, jsonapi_client):
        update = mock.Mock(return_value=None)
        self.make_view(api, update)

        response = jsonapi_client.patch(self.url, json={'data': {'type': 'example', 'attributes': {'body': 'x'}}})

        assert response.status_code == 204
        assert update.called

    def test_mismatched_attributes_id_without_body_id_is_rejected(self, api, jsonapi_client):
        update = mock.Mock()
        self.make_view(api, update)

        response = jsonapi_client.patch(self.url, json={'data': {
            'type': 'example', 'attributes': {'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a5', 'body': 'x'}}})

        assert response.status_code == 409
        assert not update.called

    def test_mismatched_attributes_id_with_matching_body_id_is_rejected(self, api, jsonapi_client):
        update = mock.Mock()
        self.make_view(api, update)

        response = jsonapi_client.patch(self.url, json={'data': {
            'type': 'example',
            'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a4',
            'attributes': {'id': 'f60717a3-7dc2-4f1a-bdf4-f2804c3127a5', 'body': 'x'}}})

        assert response.status_code == 409
        assert not update.called

    def test_numeric_body_id_matching_url_is_accepted(self, api, jsonapi_client):
        class IntSchema(marshmallow_jsonapi.Schema):
            id = fields.Int()
            body = fields.Str()

            class Meta:
                type_ = 'example'

        class ExampleDetailView(resources.ResourceDetail):
            schema = IntSchema

            def update(self, id, data):
                return None

        api.route(ExampleDetailView, 'example_detail', '/examples/<id>/')

        response = jsonapi_client.patch('/examples/1/', json={'data': {
            'type': 'example', 'id': 1, 'attributes': {'body': 'x'}}})

        assert response.status_code == 204

    def test_body_without_data_member_does_not_crash(self, api, jsonapi_client):
        self.make_view(api, mock.Mock())

        response = jsonapi_client.patch(self.url, json={'nodata': True})

        assert response.status_code == 422
