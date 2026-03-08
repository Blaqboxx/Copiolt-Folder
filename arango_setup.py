from arango import ArangoClient
import os

# ArangoDB connection setup
def get_arango_connection():
    client = ArangoClient(hosts=os.getenv('ARANGODB_HOST', 'http://localhost:8529'))
    db = client.db(os.getenv('ARANGODB_DB', 'test'), username=os.getenv('ARANGODB_USER', 'root'), password=os.getenv('ARANGODB_PASS', ''))
    return db

# Example schema setup: create collections and graph

def setup_schema(db):
    if not db.has_collection('utterances'):
        db.create_collection('utterances')
    if not db.has_collection('entities'):
        db.create_collection('entities')
    if not db.has_graph('conversation_graph'):
        db.create_graph('conversation_graph')
    graph = db.graph('conversation_graph')
    if not graph.has_edge_definition('utterance_entity'):
        graph.create_edge_definition(
            edge_collection='utterance_entity',
            from_collections=['utterances'],
            to_collections=['entities']
        )
    print('ArangoDB schema setup complete.')

if __name__ == '__main__':
    db = get_arango_connection()
    setup_schema(db)
