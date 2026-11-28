# Structured notes

Skeleton follows the paper's own headings; every note carries page + bbox + block id.

## BERT: Pre-training of Deep Bidirectional Transformers for  (p1)
_no role-matched note in this section_

## Language Understanding  (p1)
_no role-matched note in this section_

## Abstract  (p1)
- **method** `n001` p1 bbox [89.0, 245.8, 273.3, 255.8] · We introduce a new language representa-

## arXiv:1810.04805v2 [cs.CL] 24 May 2019  (p1)
- **data** `n004` p1 bbox [89.0, 429.3, 273.3, 546.8] · It obtains new state-of-the-art results on eleven natural language processing tasks, including pushing the GLUE score to 80.5% (7.7% point absolute improvement), MultiNLI accuracy to 86.7% (4.6% absolute improvement), SQuAD v1.1 question answering Test F1 to 93.2 (1.5 point absolute improvement) and SQuAD v2.0 Test F1 to 83.1 (5.1 point absolute improvement).
- **method** `n002` p1 bbox [89.0, 257.7, 273.3, 423.2] · tion model called BERT, which stands for Bidirectional Encoder Representations from Transformers.
- **method** `n003` p1 bbox [89.0, 257.7, 273.3, 423.2] · As a result, the pre-trained BERT model can be finetuned with just one additional output layer to create state-of-the-art models for a wide range of tasks, such as question answering and language inference, without substantial taskspecific architecture modifications.

## 1 Introduction  (p1)
- **method** `n005` p1 bbox [307.3, 225.2, 525.5, 670.8] · The two approaches share the same objective function during pre-training, where they use unidirectional language models to learn general language representations.
- **method** `n007` p1 bbox [307.3, 225.2, 525.5, 670.8] · For example, in OpenAI GPT, the authors use a left-to-right architecture, where every token can only attend to previous tokens in the self-attention layers of the Transformer (Vaswani et al., 2017).
- **method** `n009` p1 bbox [307.3, 225.2, 525.5, 670.8] · In this paper, we improve the fine-tuning based approaches by proposing BERT: Bidirectional Encoder Representations
- **method** `n010` p1 bbox [307.3, 673.4, 525.5, 765.6] · BERT alleviates the previously mentioned unidirectionality constraint by using a “masked language model” (MLM) pre-training objective, inspired by the Cloze task (Taylor, 1953).
- **method** `n011` p1 bbox [307.3, 673.4, 525.5, 765.6] · The masked language model randomly masks some of the tokens from the input, and the objective is to predict the original vocabulary id of the masked
- **method** `n012` p2 bbox [72.0, 65.5, 290.3, 184.8] · Unlike left-to-right language model pre-training, the MLM objective enables the representation to fuse the left and the right context, which allows us to pretrain a deep bidirectional Transformer.
- **limitation** `n006` p1 bbox [307.3, 225.2, 525.5, 670.8] · The major limitation is that standard language models are unidirectional, and this limits the choice of architectures that can be used during pre-training.
- **condition** `n008` p1 bbox [307.3, 225.2, 525.5, 670.8] · Such restrictions are sub-optimal for sentence-level tasks, and could be very harmful when applying finetuning based approaches to token-level tasks such as question answering, where it is crucial to incorporate context from both directions.

## 2 Related Work  (p2)
_no role-matched note in this section_

## 2 Related Work > 2.1 Unsupervised Feature-based Approaches  (p2)
- **condition** `n013` p2 bbox [307.3, 65.5, 525.5, 511.7] · When integrating contextual word embeddings with existing task-specific architectures, ELMo advances the state of the art for several major NLP benchmarks (Peters et al., 2018a) including question answering (Rajpurkar et al., 2016), sentiment analysis (Socher et al., 2013), and named entity recognition (Tjong Kim Sang and De Meulder, 2003).

## 2 Related Work > 2.2 Unsupervised Fine-tuning Approaches  (p2)
- **data** `n014` p2 bbox [307.3, 549.8, 525.5, 765.6] · At least partly due to this advantage, OpenAI GPT (Radford et al., 2018) achieved previously state-of-the-art results on many sentencelevel tasks from the GLUE benchmark (Wang et al., 2018a).
- **method** `n015` p3 bbox [72.0, 340.6, 290.3, 378.6] · ing and auto-encoder objectives have been used for pre-training such models (Howard and Ruder, 2018; Radford et al., 2018; Dai and Le, 2015).

## 2 Related Work > 2.3 Transfer Learning from Supervised Data  (p3)
- **data** `n016` p3 bbox [72.0, 409.5, 290.3, 528.8] · Computer vision research has also demonstrated the importance of transfer learning from large pre-trained models, where an effective recipe is to fine-tune models pre-trained with ImageNet (Deng et al., 2009; Yosinski et al., 2014).

## 3 BERT  (p3)
- **question** `n023` p4 bbox [72.0, 65.4, 290.3, 470.4] · Second, we add a learned embedding to every token indicating whether it belongs to sentence A or sentence B.
- **method** `n017` p3 bbox [72.0, 564.7, 290.3, 765.6] · We introduce BERT and its detailed implementation in this section.
- **method** `n018` p3 bbox [72.0, 564.7, 290.3, 765.6] · A distinctive feature of BERT is its unified architecture across different tasks.
- **method** `n019` p3 bbox [307.3, 340.6, 525.5, 365.1] · mal difference between the pre-trained architecture and the final downstream architecture.
- **method** `n020` p3 bbox [307.3, 377.3, 525.5, 701.2] · Model Architecture BERT’s model architecture is a multi-layer bidirectional Transformer encoder based on the original implementation described in Vaswani et al.
- **method** `n021` p3 bbox [307.3, 377.3, 525.5, 701.2] · (2017) and released in the tensor2tensor library.^{1} Because the use of Transformers has become common and our implementation is almost identical to the original, we will omit an exhaustive background description of the model architecture and refer readers to Vaswani et al.
- **method** `n022` p4 bbox [72.0, 65.4, 290.3, 470.4] · We use WordPiece embeddings (Wu et al., 2016) with a 30,000 token vocabulary.

## 3 BERT > 3.1 Pre-training BERT  (p4)
- **data** `n028` p4 bbox [307.3, 471.1, 525.5, 726.0] · In order to train a model that understands sentence relationships, we pre-train for a binarized next sentence prediction task that can be trivially generated from any monolingual corpus.
- **data** `n029` p4 bbox [307.3, 471.1, 525.5, 726.0] · Specifically, when choosing the sentences A and B for each pretraining example, 50% of the time B is the actual next sentence that follows A (labeled as IsNext), and 50% of the time it is a random sentence from the corpus (labeled as NotNext).
- **data** `n032` p5 bbox [72.0, 320.1, 290.3, 466.6] · For the pre-training corpus we use the BooksCorpus (800M words) (Zhu et al., 2015) and English Wikipedia (2,500M words).
- **data** `n034` p5 bbox [72.0, 320.1, 290.3, 466.6] · It is critical to use a document-level corpus rather than a shuffled sentence-level corpus such as the Billion Word Benchmark (Chelba et al., 2013) in order to extract long contiguous sequences.
- **method** `n025` p4 bbox [72.0, 736.2, 290.3, 765.1] · former is often referred to as a “Transformer encoder” while the left-context-only version is referred to as a “Transformer decoder” since it can be used for text generation.
- **method** `n033` p5 bbox [72.0, 320.1, 290.3, 466.6] · For the pre-training corpus we use the BooksCorpus (800M words) (Zhu et al., 2015) and English Wikipedia (2,500M words).
- **finding** `n031` p4 bbox [307.3, 733.8, 525.5, 765.1] · ^{5}The final model achieves 97%-98% accuracy on NSP. ^{6}The vector C is not a meaningful sentence representation without fine-tuning, since it was trained with NSP.
- **limitation** `n024` p4 bbox [72.0, 502.2, 290.3, 580.9] · (2018), we do not use traditional left-to-right or right-to-left language models to pre-train BERT.
- **limitation** `n026` p4 bbox [307.3, 65.5, 525.5, 455.8] · To mitigate this, we do not always replace “masked” words with the actual [MASK] token.
- **condition** `n027` p4 bbox [307.3, 65.5, 525.5, 455.8] · If the i-th token is chosen, we replace the i-th token with (1) the [MASK] token 80% of the time (2) a random token 10% of the time (3) the unchanged i-th token 10% of the time.
- **condition** `n030` p4 bbox [307.3, 471.1, 525.5, 726.0] · Specifically, when choosing the sentences A and B for each pretraining example, 50% of the time B is the actual next sentence that follows A (labeled as IsNext), and 50% of the time it is a random sentence from the corpus (labeled as NotNext).

## 3 BERT > 3.2 Fine-tuning BERT  (p5)
- **question** `n035` p5 bbox [72.0, 497.0, 290.3, 765.6] · Fine-tuning is straightforward since the selfattention mechanism in the Transformer allows BERT to model many downstream tasks— whether they involve single text or text pairs—by swapping out the appropriate inputs and outputs.

## 4 Experiments  (p5)
_no role-matched note in this section_

## 4 Experiments > 4.1 GLUE  (p5)
- **data** `n036` p5 bbox [307.3, 516.0, 525.5, 716.6] · The General Language Understanding Evaluation (GLUE) benchmark (Wang et al., 2018a) is a collection of diverse natural language understanding tasks.
- **data** `n037` p5 bbox [307.3, 516.0, 525.5, 716.6] · Detailed descriptions of GLUE datasets are included in Appendix B.1.
- **data** `n038` p5 bbox [307.3, 516.0, 525.5, 716.6] · To fine-tune on GLUE, we represent the input sequence (for single sentence or sentence pairs) as described in Section 3, and use the final hidden vector C ∈ R^{H} corresponding to the first input token ([CLS]) as the aggregate representation.
- **data** `n039` p5 bbox [307.3, 723.8, 525.5, 765.1] · ^{7}For example, the BERT SQuAD model can be trained in around 30 minutes on a single Cloud TPU to achieve a Dev F1 score of 91.0%. ^{8}See (10) in https://gluebenchmark.com/faq.
- **data** `n041` p6 bbox [72.0, 164.7, 525.5, 222.5] · Table 1: GLUE Test results, scored by the evaluation server (https://gluebenchmark.com/leaderboard).
- **data** `n042` p6 bbox [72.0, 164.7, 525.5, 222.5] · The “Average” column is slightly different than the official GLUE score, since we exclude the problematic WNLI set.^{8} BERT and OpenAI GPT are singlemodel, single task.
- **data** `n043` p6 bbox [72.0, 251.3, 290.3, 411.9] · We use a batch size of 32 and fine-tune for 3 epochs over the data for all GLUE tasks.
- **data** `n048` p6 bbox [72.0, 414.5, 290.3, 629.3] · For the largest and most widely reported GLUE task, MNLI, BERT obtains a 4.6% absolute accuracy improvement.
- **data** `n049` p6 bbox [72.0, 414.5, 290.3, 629.3] · On the official GLUE leaderboard^{10}, BERT_{LARGE} obtains a score of 80.5, compared to OpenAI GPT, which obtains 72.8 as of the date of writing.
- **method** `n044` p6 bbox [72.0, 251.3, 290.3, 411.9] · We use a batch size of 32 and fine-tune for 3 epochs over the data for all GLUE tasks.
- **method** `n045` p6 bbox [72.0, 251.3, 290.3, 411.9] · With random restarts, we use the same pre-trained checkpoint but perform different fine-tuning data shuffling and classifier layer initialization.^{9} Results are presented in Table 1.
- **method** `n047` p6 bbox [72.0, 414.5, 290.3, 629.3] · Note that BERT_{BASE} and OpenAI GPT are nearly identical in terms of model architecture apart from the attention masking.
- **finding** `n040` p5 bbox [307.3, 723.8, 525.5, 765.1] · ^{7}For example, the BERT SQuAD model can be trained in around 30 minutes on a single Cloud TPU to achieve a Dev F1 score of 91.0%. ^{8}See (10) in https://gluebenchmark.com/faq.
- **finding** `n046` p6 bbox [72.0, 414.5, 290.3, 629.3] · BERT_{BASE} and BERT_{LARGE} outperform all systems on all tasks by a substantial margin, obtaining 4.5% and 7.0% respective average accuracy improvement over the prior state of the art.

## 4 Experiments > 4.2 SQuAD v1.1  (p6)
- **data** `n050` p6 bbox [72.0, 661.6, 290.3, 713.1] · The Stanford Question Answering Dataset (SQuAD v1.1) is a collection of 100k crowdsourced question/answer pairs (Rajpurkar et al., 2016).
- **data** `n051` p6 bbox [72.0, 723.8, 290.3, 765.1] · ^{9}The GLUE data set distribution does not include the Test labels, and we only made a single GLUE evaluation server submission for each of BERT_{BASE} and BERT_{LARGE}. ^{10}https://gluebenchmark.com/leaderboard
- **data** `n054` p6 bbox [307.3, 420.6, 525.5, 732.0] · The top results from the SQuAD leaderboard do not have up-to-date public system descriptions available,^{11} and are allowed to use any public data when training their systems.
- **data** `n056` p6 bbox [307.3, 420.6, 525.5, 732.0] · We therefore use modest data augmentation in our system by first fine-tuning on TriviaQA (Joshi et al., 2017) befor fine-tuning on SQuAD.
- **method** `n052` p6 bbox [307.3, 420.6, 525.5, 732.0] · The training objective is the sum of the log-likelihoods of the correct start and end positions.
- **method** `n053` p6 bbox [307.3, 420.6, 525.5, 732.0] · We fine-tune for 3 epochs with a learning rate of 5e-5 and a batch size of 32.
- **finding** `n057` p6 bbox [307.3, 420.6, 525.5, 732.0] · Our best performing system outperforms the top leaderboard system by +1.5 F1 in ensembling and +1.3 F1 as a single system.
- **condition** `n055` p6 bbox [307.3, 420.6, 525.5, 732.0] · The top results from the SQuAD leaderboard do not have up-to-date public system descriptions available,^{11} and are allowed to use any public data when training their systems.

## 4 Experiments > 84.2 91.1 85.1 91.8  (p7)
- **data** `n058` p7 bbox [72.0, 251.1, 290.3, 285.0] · Table 2: SQuAD 1.1 results.
- **data** `n059` p7 bbox [72.0, 447.6, 290.3, 469.5] · Table 3: SQuAD 2.0 results.

## 4 Experiments > 4.3 SQuAD v2.0  (p7)
- **data** `n060` p7 bbox [72.0, 550.4, 290.3, 724.5] · The SQuAD 2.0 task extends the SQuAD 1.1 problem definition by allowing for the possibility that no short answer exists in the provided paragraph, making the problem more realistic.
- **data** `n061` p7 bbox [72.0, 550.4, 290.3, 724.5] · We use a simple approach to extend the SQuAD v1.1 BERT model for this task.
- **data** `n063` p7 bbox [307.3, 176.9, 525.5, 212.3] · Table 4: SWAG Dev and Test accuracies._{}^{†}Human performance is measured with 100 samples, as reported in the SWAG paper.
- **method** `n062` p7 bbox [72.0, 550.4, 290.3, 724.5] · We use a simple approach to extend the SQuAD v1.1 BERT model for this task.
- **condition** `n064` p7 bbox [307.3, 241.8, 525.5, 266.7] · We predict a non-null ˆ answer when ˆ

## 4 Experiments > 4.4 SWAG  (p7)
- **data** `n065` p7 bbox [307.3, 434.7, 525.5, 690.6] · The Situations With Adversarial Generations (SWAG) dataset contains 113k sentence-pair completion examples that evaluate grounded commonsense inference (Zellers et al., 2018).
- **data** `n066` p7 bbox [307.3, 434.7, 525.5, 690.6] · When fine-tuning on the SWAG dataset, we construct four input sequences, each containing the concatenation of the given sentence (sentence A) and a possible continuation (sentence B).
- **method** `n068` p7 bbox [307.3, 434.7, 525.5, 690.6] · We fine-tune the model for 3 epochs with a learning rate of 2e-5 and a batch size of 16.
- **finding** `n069` p7 bbox [307.3, 434.7, 525.5, 690.6] · BERT_{LARGE} outperforms the authors’ baseline ESIM+ELMo system by +27.1% and OpenAI GPT by 8.3%.
- **condition** `n067` p7 bbox [307.3, 434.7, 525.5, 690.6] · When fine-tuning on the SWAG dataset, we construct four input sequences, each containing the concatenation of the given sentence (sentence A) and a possible continuation (sentence B).

## 5 Ablation Studies  (p7)
- **data** `n070` p8 bbox [135.8, 76.9, 292.1, 95.8] · MNLI-m QNLI MRPC SST-2 SQuAD (Acc) (Acc) (Acc) (Acc) (F1)
- **method** `n071` p8 bbox [72.0, 155.5, 290.3, 237.2] · Table 5: Ablation over the pre-training tasks using the BERT_{BASE} architecture. “No NSP” is trained without the next sentence prediction task. “LTR & No NSP” is trained as a left-to-right LM without the next sentence prediction, like OpenAI GPT. “+ BiLSTM” adds a randomly initialized BiLSTM on top of the “LTR + No NSP” model during fine-tuning.

## 5 Ablation Studies > 5.1 Effect of Pre-training Tasks  (p8)
- **data** `n072` p8 bbox [72.0, 386.3, 290.3, 765.6] · This is directly comparable to OpenAI GPT, but using our larger training dataset, our input representation, and our fine-tuning scheme.
- **data** `n073` p8 bbox [72.0, 386.3, 290.3, 765.6] · In Table 5, we show that removing NSP hurts performance significantly on QNLI, MNLI, and SQuAD 1.1.
- **data** `n074` p8 bbox [72.0, 386.3, 290.3, 765.6] · The LTR model performs worse than the MLM model on all tasks, with large drops on MRPC and SQuAD.
- **data** `n075` p8 bbox [72.0, 386.3, 290.3, 765.6] · For SQuAD it is intuitively clear that a LTR model will perform poorly at token predictions, since the token-level hidden states have no rightside context.
- **data** `n076` p8 bbox [72.0, 386.3, 290.3, 765.6] · This does significantly improve results on SQuAD, but the
- **data** `n077` p8 bbox [307.3, 65.5, 525.5, 240.5] · The BiLSTM hurts performance on the GLUE tasks.

## 5 Ablation Studies > 5.2 Effect of Model Size  (p8)
- **data** `n078` p8 bbox [307.3, 277.5, 525.5, 765.6] · Results on selected GLUE tasks are shown in Table 6.
- **method** `n079` p8 bbox [307.3, 277.5, 525.5, 765.6] · (2017) is (L=6, H=1024, A=16) with 100M parameters for the encoder, and the largest Transformer we have found in the literature is (L=64, H=512, A=2) with 235M parameters (Al-Rfou et al., 2018).
- **condition** `n080` p8 bbox [307.3, 277.5, 525.5, 765.6] · However, we believe that this is the first work to demonstrate convincingly that scaling to extreme model sizes also leads to large improvements on very small scale tasks, provided that the model has been sufficiently pre-trained.
- **condition** `n081` p9 bbox [72.0, 65.5, 290.3, 252.5] · Both of these prior works used a featurebased approach — we hypothesize that when the model is fine-tuned directly on the downstream tasks and uses only a very small number of randomly initialized additional parameters, the taskspecific models can benefit from the larger, more expressive pre-trained representations even when downstream task data is very small.

## 5 Ablation Studies > 5.3 Feature-based Approach with BERT  (p9)
- **data** `n083` p9 bbox [72.0, 285.5, 290.3, 581.7] · In this section, we compare the two approaches by applying BERT to the CoNLL-2003 Named Entity Recognition (NER) task (Tjong Kim Sang and De Meulder, 2003).
- **data** `n085` p9 bbox [85.6, 622.4, 276.7, 631.4] · #L #H #A LM (ppl) MNLI-m MRPC SST-2
- **data** `n086` p9 bbox [307.3, 236.2, 525.5, 282.0] · Table 7: CoNLL-2003 Named Entity Recognition results.
- **method** `n082` p9 bbox [72.0, 285.5, 290.3, 581.7] · First, not all tasks can be easily represented by a Transformer encoder architecture, and therefore require a task-specific model architecture to be added.
- **method** `n084` p9 bbox [72.0, 285.5, 290.3, 581.7] · In the input to BERT, we use a case-preserving WordPiece model, and we include the maximal document context provided by the data.
- **method** `n087` p9 bbox [307.3, 313.5, 525.5, 351.5] · We use the representation of the first sub-token as the input to the token-level classifier over the NER label set.
- **method** `n088` p9 bbox [307.3, 358.0, 525.5, 450.2] · To ablate the fine-tuning approach, we apply the feature-based approach by extracting the activations from one or more layers without fine-tuning any parameters of BERT.

## 6 Conclusion  (p9)
_no role-matched note in this section_

## References  (p10)
- **question** `n100` p12 bbox [72.0, 393.9, 290.3, 436.7] · How transferable are features in deep neural networks?
- **data** `n089` p10 bbox [72.0, 404.5, 290.3, 458.3] · A large annotated corpus for learning natural language inference.
- **data** `n090` p10 bbox [72.0, 630.4, 290.3, 684.2] · One billion word benchmark for measuring progress in statistical language modeling. arXiv preprint arXiv:1312.3005.
- **data** `n092` p10 bbox [307.3, 350.7, 525.5, 382.6] · ImageNet: A Large-Scale Hierarchical Image Database.
- **data** `n093` p10 bbox [307.3, 394.4, 525.5, 437.3] · Automatically constructing a corpus of sentential paraphrases.
- **data** `n094` p11 bbox [72.0, 66.2, 290.3, 109.1] · Triviaqa: A large scale distantly supervised challenge dataset for reading comprehension.
- **data** `n096` p11 bbox [307.3, 193.5, 525.5, 247.3] · Squad: 100,000+ questions for machine comprehension of text.
- **data** `n097` p11 bbox [307.3, 478.9, 525.5, 521.7] · Introduction to the conll-2003 shared task: Language-independent named entity recognition.
- **data** `n098` p11 bbox [307.3, 733.5, 525.5, 765.4] · Glue: A multi-task benchmark and analysis platform
- **data** `n099` p12 bbox [72.0, 251.9, 290.3, 294.7] · A broad-coverage challenge corpus for sentence understanding through inference.
- **data** `n101` p12 bbox [72.0, 514.0, 290.3, 567.8] · Swag: A large-scale adversarial dataset for grounded commonsense inference.
- **method** `n091` p10 bbox [307.3, 142.8, 525.5, 163.7] · A unified architecture for natural language processing: Deep
- **method** `n095` p11 bbox [307.3, 66.2, 525.5, 131.0] · Dissecting contextual word embeddings: Architecture and representation.

## A Additional Details for BERT  (p12)
- **method** `n103` p12 bbox [307.3, 564.8, 525.5, 765.6] · The advantage of this procedure is that the Transformer encoder does not know which words it will be asked to predict or which have been replaced by random words, so it is forced to keep a distributional contextual representation of every input token.
- **method** `n104` p13 bbox [72.0, 183.5, 525.5, 241.2] · In addition to the architecture differences, BERT and OpenAI GPT are fine-tuning approaches, while ELMo is a feature-based approach.
- **condition** `n102` p12 bbox [307.3, 295.9, 525.5, 374.6] · Masked LM and the Masking Procedure Assuming the unlabeled sentence is my dog is hairy, and during the random masking procedure we chose the 4-th token (which corresponding to hairy), our masking procedure can be further illustrated by

## A.2 Pre-training Procedure  (p13)
- **data** `n105` p13 bbox [72.0, 537.5, 290.3, 765.6] · To generate each training input sequence, we sample two spans of text from the corpus, which we refer to as “sentences” even though they are typically much longer than single sentences (but can be shorter also).
- **data** `n107` p13 bbox [307.3, 265.0, 525.5, 575.1] · epochs over the 3.3 billion word corpus.
- **method** `n106` p13 bbox [72.0, 537.5, 290.3, 765.6] · We train with batch size of 256 sequences (256 sequences * 512 tokens = 128,000 tokens/batch) for 1,000,000 steps, which is approximately 40
- **method** `n108` p13 bbox [307.3, 265.0, 525.5, 575.1] · We use Adam with learning rate of 1e-4, β_{1} = 0.9, β_{2} = 0.999, L2 weight decay of 0.01, learning rate warmup over the first 10,000 steps, and linear decay of the learning rate.
- **method** `n109` p13 bbox [307.3, 265.0, 525.5, 575.1] · We use a dropout probability of 0.1 on all layers.
- **method** `n110` p13 bbox [307.3, 265.0, 525.5, 575.1] · We use a gelu activation (Hendrycks and Gimpel, 2016) rather than the standard relu, following OpenAI GPT.
- **method** `n111` p13 bbox [307.3, 265.0, 525.5, 575.1] · Then, we train the rest 10% of the steps of sequence of 512 to learn the positional embeddings.

## A.3 Fine-tuning Procedure  (p13)
_no role-matched note in this section_

## OpenAI GPT  (p14)
- **data** `n113` p14 bbox [72.0, 239.6, 290.3, 508.1] · The most comparable existing pre-training method to BERT is OpenAI GPT, which trains a left-to-right Transformer LM on a large text corpus.
- **method** `n112` p14 bbox [72.0, 239.6, 290.3, 508.1] · Note that in addition to the architecture differences, BERT and OpenAI GPT are finetuning approaches, while ELMo is a feature-based approach.

## Tasks  (p14)
_no role-matched note in this section_

## B Detailed Experimental Setup  (p14)
_no role-matched note in this section_

## B.1 Detailed Descriptions for the GLUE  (p14)
- **question** `n118` p14 bbox [307.3, 497.3, 525.5, 576.1] · Given a pair of sentences, the goal is to predict whether the second sentence is an entailment, contradiction, or neutral with respect to the first one.
- **question** `n121` p15 bbox [72.0, 487.1, 525.5, 525.2] · SST-2 The Stanford Sentiment Treebank is a for whether the sentences in the pair are semantibinary single-sentence classification task consist- cally equivalent (Dolan and Brockett, 2005). ing of sentences extracted from movie reviews
- **question** `n125` p15 bbox [72.0, 589.9, 290.3, 600.8] · the goal is to predict whether an English sentence
- **data** `n114` p14 bbox [333.6, 378.3, 453.0, 389.2] · Benchmark Experiments.
- **data** `n115` p14 bbox [307.3, 395.9, 525.5, 406.8] · Our GLUE results in Table1 are obtained
- **data** `n116` p14 bbox [307.3, 435.9, 525.5, 488.1] · The GLUE benchmark includes the following datasets, the descriptions of which were originally summarized in Wang et al.
- **data** `n117` p14 bbox [307.3, 497.3, 525.5, 576.1] · MNLI Multi-Genre Natural Language Inference is a large-scale, crowdsourced entailment classification task (Williams et al., 2018).
- **data** `n120` p14 bbox [307.3, 646.2, 525.5, 765.6] · QNLI Question Natural Language Inference is a version of the Stanford Question Answering Dataset (Rajpurkar et al., 2016) which has been converted to a binary classification task (Wang et al., 2018a).
- **data** `n122` p15 bbox [307.3, 537.3, 525.5, 548.2] · nary entailment task similar to MNLI, but with
- **data** `n123` p15 bbox [72.0, 562.7, 290.3, 573.7] · CoLA The Corpus of Linguistic Acceptability is
- **data** `n124` p15 bbox [307.3, 587.5, 525.5, 598.4] · guage inference dataset (Levesque et al., 2011).
- **data** `n126` p15 bbox [307.3, 601.0, 525.5, 611.9] · The GLUE webpage notes that there are issues
- **data** `n127` p15 bbox [307.3, 610.6, 525.5, 625.5] · with the construction of this dataset,_{}^{15} and every
- **data** `n128` p15 bbox [307.3, 628.1, 525.5, 639.0] · trained system that’s been submitted to GLUE has
- **data** `n129` p15 bbox [72.0, 638.3, 525.5, 703.5] · They were annotated with a score from 1 GLUE submission, we always predicted the mato 5 denoting how similar the two sentences are in
- **data** `n130` p15 bbox [72.0, 727.5, 290.3, 738.5] · MRPC Microsoft Research Paraphrase Corpus
- **data** `n131` p15 bbox [72.0, 741.1, 397.4, 754.3] · consists of sentence pairs automatically extracted task training with MNLI.
- **condition** `n119` p14 bbox [307.3, 585.3, 525.5, 637.0] · QQP Quora Question Pairs is a binary classification task where the goal is to determine if two questions asked on Quora are semantically equivalent (Chen et al., 2018).

## C Additional Ablation Studies  (p16)
_no role-matched note in this section_

## C.1 Effect of Number of Training Steps  (p16)
- **question** `n133` p16 bbox [80.7, 199.6, 290.3, 291.8] · Question: Does BERT really need such a large amount of pre-training (128,000 words/batch * 1,000,000 steps) to achieve high fine-tuning accuracy?
- **question** `n137` p16 bbox [80.7, 305.9, 290.3, 425.2] · Question: Does MLM pre-training converge slower than LTR pre-training, since only 15% of words are predicted in each batch rather than every word?
- **data** `n132` p16 bbox [72.0, 132.6, 290.3, 184.2] · Figure 5 presents MNLI Dev accuracy after finetuning from a checkpoint that has been pre-trained for k steps.
- **data** `n134` p16 bbox [80.7, 199.6, 290.3, 291.8] · Answer: Yes, BERT_{BASE} achieves almost 1.0% additional accuracy on MNLI when trained on 1M steps compared to 500k steps.
- **finding** `n135` p16 bbox [80.7, 199.6, 290.3, 291.8] · Answer: Yes, BERT_{BASE} achieves almost 1.0% additional accuracy on MNLI when trained on 1M steps compared to 500k steps.
- **condition** `n136` p16 bbox [80.7, 199.6, 290.3, 291.8] · Answer: Yes, BERT_{BASE} achieves almost 1.0% additional accuracy on MNLI when trained on 1M steps compared to 500k steps.

## C.2 Ablation for Different Masking  (p16)
_no role-matched note in this section_

## Procedures  (p16)
- **data** `n140` p16 bbox [75.0, 596.9, 94.8, 656.3] · MNLI Dev Accuracy 82
- **data** `n141` p16 bbox [72.0, 716.0, 290.3, 761.8] · This shows the MNLI accuracy after fine-tuning, starting from model parameters that have been pre-trained for k steps.
- **data** `n142` p16 bbox [307.3, 65.5, 525.5, 198.3] · We report the Dev results for both MNLI and NER.
- **method** `n138` p16 bbox [72.0, 472.9, 290.3, 551.5] · In Section 3.1, we mention that BERT uses a mixed strategy for masking the target tokens when pre-training with the masked language model (MLM) objective.
- **condition** `n139` p16 bbox [72.0, 472.9, 290.3, 551.5] · In Section 3.1, we mention that BERT uses a mixed strategy for masking the target tokens when pre-training with the masked language model (MLM) objective.
- **condition** `n143` p16 bbox [307.3, 359.7, 525.5, 641.5] · However, as expected, using only the M_{ASK} strategy was problematic when applying the featurebased approach to NER.

## Role coverage

| section | question | data | method | finding | limitation | condition |
|-|-|-|-|-|-|-|
| BERT: Pre-training of Deep Bidirectional Transformers for | 0 | 0 | 0 | 0 | 0 | 0 |
| Language Understanding | 0 | 0 | 0 | 0 | 0 | 0 |
| Abstract | 0 | 0 | 1 | 0 | 0 | 0 |
| arXiv:1810.04805v2 [cs.CL] 24 May 2019 | 0 | 1 | 2 | 0 | 0 | 0 |
| 1 Introduction | 0 | 0 | 6 | 0 | 1 | 1 |
| 2 Related Work | 0 | 0 | 0 | 0 | 0 | 0 |
| 2.1 Unsupervised Feature-based Approaches | 0 | 0 | 0 | 0 | 0 | 1 |
| 2.2 Unsupervised Fine-tuning Approaches | 0 | 1 | 1 | 0 | 0 | 0 |
| 2.3 Transfer Learning from Supervised Data | 0 | 1 | 0 | 0 | 0 | 0 |
| 3 BERT | 1 | 0 | 6 | 0 | 0 | 0 |
| 3.1 Pre-training BERT | 0 | 4 | 2 | 1 | 2 | 2 |
| 3.2 Fine-tuning BERT | 1 | 0 | 0 | 0 | 0 | 0 |
| 4 Experiments | 0 | 0 | 0 | 0 | 0 | 0 |
| 4.1 GLUE | 0 | 9 | 3 | 2 | 0 | 0 |
| 4.2 SQuAD v1.1 | 0 | 4 | 2 | 1 | 0 | 1 |
| 84.2 91.1 85.1 91.8 | 0 | 2 | 0 | 0 | 0 | 0 |
| 4.3 SQuAD v2.0 | 0 | 3 | 1 | 0 | 0 | 1 |
| 4.4 SWAG | 0 | 2 | 1 | 1 | 0 | 1 |
| 5 Ablation Studies | 0 | 1 | 1 | 0 | 0 | 0 |
| 5.1 Effect of Pre-training Tasks | 0 | 6 | 0 | 0 | 0 | 0 |
| 5.2 Effect of Model Size | 0 | 1 | 1 | 0 | 0 | 2 |
| 5.3 Feature-based Approach with BERT | 0 | 3 | 4 | 0 | 0 | 0 |
| 6 Conclusion | 0 | 0 | 0 | 0 | 0 | 0 |
| References | 1 | 10 | 2 | 0 | 0 | 0 |
| A Additional Details for BERT | 0 | 0 | 2 | 0 | 0 | 1 |
| A.2 Pre-training Procedure | 0 | 2 | 5 | 0 | 0 | 0 |
| A.3 Fine-tuning Procedure | 0 | 0 | 0 | 0 | 0 | 0 |
| OpenAI GPT | 0 | 1 | 1 | 0 | 0 | 0 |
| Tasks | 0 | 0 | 0 | 0 | 0 | 0 |
| B Detailed Experimental Setup | 0 | 0 | 0 | 0 | 0 | 0 |
| B.1 Detailed Descriptions for the GLUE | 3 | 14 | 0 | 0 | 0 | 1 |
| C Additional Ablation Studies | 0 | 0 | 0 | 0 | 0 | 0 |
| C.1 Effect of Number of Training Steps | 2 | 2 | 0 | 1 | 0 | 1 |
| C.2 Ablation for Different Masking | 0 | 0 | 0 | 0 | 0 | 0 |
| Procedures | 0 | 3 | 1 | 0 | 0 | 2 |

roles missing: none
