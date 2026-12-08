exec(open('review/expand.py', encoding='utf-8').read())

if not done(1, 'WHAT IS A TYPE SPECIMEN'):
    insert(1, 'BARNUM BROWN', """
@title WHAT IS A TYPE SPECIMEN?
@pool history
Before we go on, it helps to know how an animal gets its scientific name.
When a paleontologist describes a new species, they choose one skeleton as the reference.
It is called the type specimen, or holotype, and it is kept in a museum, under a catalogue number, so that anyone can go back and check it.
@pool skeleton_full
Every later discovery is compared with it.
If a new fossil matches the type, it belongs to the same species.
If it does not, it might be something new.
@pool history
That is why the museum numbers we mention in this film, such as CM 9380, matter.
They are the anchors that the whole science is tied to.
A name is not an opinion.
It is a claim about a particular piece of the Earth, which anyone is free to examine.
""")
    insert(1, 'A KING IN TWO PIECES', """
@title A SENSATION
@pool history
The reaction to the discovery was immediate.
Here was the largest meat-eating land animal that anyone had ever seen, found in the American West, and described by one of the most famous scientists in the country.
Newspapers took notice, and so did the public.
@pool skeleton_full
Part of the appeal was the name.
A tyrant, a lizard and a king, in just three words, was perfect for a headline.
But part of it was the sheer scale.
A skull as long as a person's body, and teeth like daggers, made it an animal that people could not forget.
@pool skull_trex
It also helped that Osborn, the museum president, was a gifted promoter.
He understood that a dramatic animal could bring in visitors, and support, and money for more expeditions.
The tyrant lizard king became the museum's star, and it has been a star ever since.
""")
    insert(1, 'THE DINOSAUR RENAISSANCE', """
@title HOW A SKELETON GETS ITS POSE
@pool skeleton_full
There is a lesson in that tail-dragging pose, which has to do with how we study fossils.
A skeleton in a museum is never found in the pose that you see.
It is found as a jumble of bones, usually incomplete, spread across a layer of rock.
@pool field
Someone has to decide how the bones fit together, how the joints bend, and how the whole body is held.
That decision is a scientific hypothesis, built from comparison with living animals.
And like any hypothesis, it can be tested, and changed.
@pool skeleton_full
In the early twentieth century, the best comparison anyone had was a kangaroo, or a bird standing on its toes, and so the dinosaurs were drawn upright.
Later, careful study of the joints in the hip and the tail showed that this was physically impossible.
A tail dragged on the ground would have been damaged, and a body leaning back would have put the hips out of joint.
""")
