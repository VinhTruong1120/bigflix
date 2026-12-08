import { expect, test } from 'vitest';
import { displayTitle } from '../lib/title';

test.each([
  ['Shawshank Redemption, The (1994)', 'The Shawshank Redemption'],
  ['Saw (2004)', 'Saw'],
  ['Texas Chainsaw Massacre: The Beginning, The (2006)', 'The Texas Chainsaw Massacre: The Beginning'],
  ['Life Is Beautiful (La Vita è bella) (1997)', 'Life Is Beautiful (La Vita è bella)'],
  ['Awakening, The (2011)', 'The Awakening'],
  ['Matrix Reloaded, The (2003)', 'The Matrix Reloaded'],
  ['Hostel: Part II (2007)', 'Hostel: Part II'],
  ['Life Is Beautiful', 'Life Is Beautiful'],
  ['', ''],
  ['Beautiful Mind, A (2001)', 'A Beautiful Mind'],
  ['Education, An (2009)', 'An Education'],
  ['Title, The (Alternate title) (1997)', 'The Title (Alternate title)'],
  ['Title, A (Alternate title)', 'A Title (Alternate title)'],
  ['Title, An (Alternate title)', 'An Title (Alternate title)'],
  ['Title (The Other, The) (1997)', 'Title (The Other, The)'],
])('displayTitle(%j) returns %j', (raw, expected) => {
  expect(displayTitle(raw)).toBe(expected);
});
