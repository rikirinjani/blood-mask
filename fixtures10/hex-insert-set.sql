USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(100) COLLATE utf8mb4_general_ci, `note` text COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` SET `id`=1,`name`='Alice Example',`note`=X'63616c6c20416c696365204578616d706c65206f6b';
