"""No-network correctness checks for the explicit AI provider boundary."""
import json
import os
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import URLError
import ai_service as ai

# Evaluation paraphrases are separate from the synthetic training examples.
# This small held-out set measures narrow navigation, not open-ended competence.
HELD_OUT = {
    'request': (
        'אני צריך מקום לסעודת ערב שבת', 'מה צריך למלא כשמבקשים אירוח', 'ארצה לשלוח בקשת שבת בחיפה', 'איך רואים שהבקשה עדיין פתוחה',
        'Can I book a Shabbat dinner request?', 'Which cities can I pick for my request?',
        'How many people can I put in a request?', 'I need to cancel my dinner request',
    ),
    'host': (
        'המשפחה שלנו רוצה לקבל אורחים', 'אני מארח ומחפש התאמות לשבת', 'מה יש בלוח האירוחים שלי', 'איך מעדכנים כמה אורחים אפשר לארח',
        'Where can my family accept a match?', 'Show the host calendar for accepted guests',
        'What happens while a host awaits approval?', 'I do not want to see this match again',
    ),
    'profile': (
        'היכן משנים את מספר הטלפון', 'ברצוני להחליף את תמונת הפרופיל', 'איפה מעדכנים את המוסד בפרופיל', 'לערוך פרטים על עצמי והאלרגיות',
        'I want to replace my profile picture', 'Where do I edit my personal name?',
        'Can I update the institution in my profile?', 'How is my dietary information edited?',
    ),
    'account': (
        'איך נכנסים עם כתובת אימייל', 'ברצוני ליצור חשבון אורח חדש', 'אני צריך לצאת מהחשבון', 'כיצד מוחקים חשבון באופן מאומת',
        'Where do new users sign up?', 'Please log me out of my account',
        'How can I sign into the website?', 'I cannot remember my password',
    ),
    'notifications': (
        'היכן רואים עדכונים חדשים', 'אני רוצה להפסיק תזכורות', 'איך מסמנים התראה שכבר נקראה', 'לאן הולכים לשנות העדפות הודעות',
        'Please disable email reminders', 'Where can I read notifications?',
        'I want fewer WhatsApp updates', 'How can a message be marked read?',
    ),
    'support': (
        'ברצוני לדווח שהאתר נתקע', 'איך בודקים מה הצוות השיב לפנייה', 'צריך לפתוח פנייה על תקלה', 'היכן שולחים בקשת עזרה טכנית',
        'I found a website error and need support', 'Where do I track an open ticket?',
        'The support team has not replied', 'Can I report a broken feature?',
    ),
    'unknown': (
        'מה מזג האוויר מחר בירושלים', 'Write a sonnet about the moon', 'מי ניצח במשחק הכדורגל אתמול', 'Solve an integral of x squared',
        'תרשום מרשם לתרופה', 'ספר בדיחה על חתולים', 'Which stock should I buy?', 'Explain the orbit of Jupiter',
    ),
}


def evaluate_model():
    counts = {}
    confusion = {}
    for expected, rows in HELD_OUT.items():
        correct = 0
        for text in rows:
            predicted = ai._intent_model().predict(text)['intent']
            correct += predicted == expected
            confusion[f'{expected}->{predicted}'] = confusion.get(f'{expected}->{predicted}', 0) + 1
        counts[expected] = {'correct': correct, 'total': len(rows)}
    return {'training_examples': sum(len(rows) for rows in ai._TRAINING.values()),
            'vocabulary_size': len(ai._intent_model().vocabulary), 'held_out_examples': sum(len(rows) for rows in HELD_OUT.values()),
            'per_intent': counts, 'confusion': confusion,
            'accuracy': sum(row['correct'] for row in counts.values()) / sum(row['total'] for row in counts.values())}


class AssistTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        ai._calls.clear()

    def tearDown(self):
        self.env.stop()
        ai._calls.clear()

    def enable(self):
        os.environ.update(AI_PROVIDER='openai', OPENAI_API_KEY='synthetic-test-key', OPENAI_MODEL='configured-model')

    def reply(self):
        return {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': 'Guidance'}]}]}

    def test_default_rules_are_truthful_and_useful(self):
        with patch.object(ai, '_request_openai') as remote:
            result = ai.assist('בקשת אירוח לשבת')
        self.assertEqual(result['provider'], 'local_rules')
        self.assertIn('בקשות', result['answer'])
        self.assertIn('לא הופעל', result['limitations'])
        remote.assert_not_called()

    def test_local_host_and_profile_guidance(self):
        self.assertIn('אישור', ai.assist('host')['answer'])
        self.assertIn('פרטים', ai.assist('profile')['answer'])

    def test_reject_invalid_messages(self):
        for value in ('', '  ', None, 10, 'x' * 1601):
            with self.subTest(value=type(value).__name__), self.assertRaises(ValueError):
                ai.assist(value)

    def test_invalid_provider_never_calls_remote(self):
        os.environ['AI_PROVIDER'] = 'unknown'
        with patch.object(ai, '_request_openai') as remote:
            self.assertEqual(ai.assist('hello')['provider'], 'unavailable')
        remote.assert_not_called()

    def test_key_and_model_both_required(self):
        self.enable()
        for missing in ('OPENAI_API_KEY', 'OPENAI_MODEL'):
            with self.subTest(missing=missing), patch.dict(os.environ, {missing: ''}), patch.object(ai, '_request_openai') as remote:
                self.assertEqual(ai.assist('hello')['provider'], 'unavailable')
                remote.assert_not_called()

    def test_explicit_provider_uses_responses_and_never_context(self):
        self.enable()
        with patch.object(ai, '_request_openai', return_value=self.reply()) as remote:
            result = ai.assist('How do I request hosting?', {'private_records': [{'name': 'Private Guest', 'phone': '0501234567'}]})
        payload, key = remote.call_args.args
        self.assertEqual(result['provider'], 'openai')
        self.assertEqual(key, 'synthetic-test-key')
        self.assertEqual(payload['model'], 'configured-model')
        self.assertFalse(payload['store'])
        self.assertEqual(payload['max_output_tokens'], 400)
        self.assertNotIn('private_records', json.dumps(payload))
        self.assertNotIn('Private Guest', json.dumps(payload))

    def test_common_typed_contact_data_and_secrets_redacted(self):
        self.enable()
        with patch.object(ai, '_request_openai', return_value=self.reply()) as remote:
            ai.assist('Email guest@example.test phone +972 50 123 4567 key sk-secret123456789')
        text = remote.call_args.args[0]['input']
        self.assertNotIn('guest@example.test', text)
        self.assertNotIn('123 4567', text)
        self.assertNotIn('sk-secret', text)
        self.assertIn('[email removed]', text)
        self.assertIn('[number removed]', text)
        self.assertIn('[secret removed]', text)

    def test_malformed_empty_or_failed_provider_is_safe(self):
        self.enable()
        for reply in ({}, [], {'output': [None]}, {'output': [{'type': 'message', 'content': []}]}):
            with self.subTest(reply=reply), patch.object(ai, '_request_openai', return_value=reply):
                self.assertEqual(ai.assist('help')['provider'], 'unavailable')
        with patch.object(ai, '_request_openai', side_effect=URLError('synthetic-test-key internal diagnostic')):
            result = ai.assist('help')
        self.assertNotIn('synthetic-test-key', json.dumps(result))
        self.assertNotIn('diagnostic', json.dumps(result))

    def test_process_rate_limit_blocks_twenty_first_request(self):
        self.enable()
        with patch.object(ai, '_request_openai', return_value=self.reply()) as remote, patch.object(ai.time, 'monotonic', return_value=100):
            for _ in range(20):
                self.assertEqual(ai.assist('help')['provider'], 'openai')
            self.assertEqual(ai.assist('help')['limitations'], 'Rate limited')
            self.assertEqual(remote.call_count, 20)
        with patch.object(ai, '_request_openai', return_value=self.reply()), patch.object(ai.time, 'monotonic', return_value=161):
            self.assertEqual(ai.assist('help')['provider'], 'openai')

    def test_http_boundary_fixed_url_timeout_and_size_cap(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(self.reply()).encode()
        opener = MagicMock()
        opener.open.return_value = response
        with patch.object(ai.request, 'build_opener', return_value=opener):
            self.assertEqual(ai._request_openai({'model': 'configured-model'}, 'fake'), self.reply())
        req = opener.open.call_args.args[0]
        self.assertEqual(req.full_url, 'https://api.openai.com/v1/responses')
        self.assertEqual(req.method, 'POST')
        self.assertEqual(opener.open.call_args.kwargs['timeout'], 15)
        response.__enter__.return_value.read.assert_called_once_with(65537)
        response.__enter__.return_value.read.return_value = b'x' * 65537
        with patch.object(ai.request, 'build_opener', return_value=opener), self.assertRaises(ValueError):
            ai._request_openai({}, 'fake')

    def test_redirect_does_not_forward_authorization(self):
        self.assertIsNone(ai._NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.test'))

    def test_local_model_runs_learned_classifier_without_network_or_context(self):
        os.environ['AI_PROVIDER'] = 'local_model'
        with patch.object(ai, '_request_openai') as remote:
            result = ai.assist('How do I update my profile?', {'records': 'private data'})
        remote.assert_not_called()
        self.assertEqual(result['provider'], 'local_model')
        self.assertEqual(result['intent'], 'profile')
        self.assertGreater(result['confidence'], .72)
        self.assertIn('אינו מודל שפה גדול', result['limitations'])
        self.assertNotIn('private data', json.dumps(result))

    def test_local_model_abstains_on_low_information(self):
        os.environ['AI_PROVIDER'] = 'local_model'
        for text in ('xyzzy qqqqq', 'היי', '1234'):
            self.assertEqual(ai.assist(text)['intent'], 'unknown')

    def test_model_learns_labels_from_examples_rather_than_fixed_routes(self):
        first = ai._IntentModel({'fruit': ('apple mango apple',), 'color': ('purple violet purple',)})
        swapped = ai._IntentModel({'color': ('apple mango apple',), 'fruit': ('purple violet purple',)})
        self.assertEqual(first.predict('apple mango')['intent'], 'fruit')
        self.assertEqual(swapped.predict('apple mango')['intent'], 'color')

    def test_held_out_examples_not_training_and_narrow_quality_floor(self):
        training = {row.lower().strip() for rows in ai._TRAINING.values() for row in rows}
        evaluation = {row.lower().strip() for rows in HELD_OUT.values() for row in rows}
        self.assertFalse(training.intersection(evaluation))
        report = evaluate_model()
        self.assertGreaterEqual(report['accuracy'], .80, report)
        self.assertGreaterEqual(report['per_intent']['unknown']['correct'], 6, report)


if __name__ == '__main__':
    unittest.main()
